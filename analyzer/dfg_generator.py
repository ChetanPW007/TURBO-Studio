def find_uses(node):
    """
    Traverses the AST subtree to find all variables that are read (used).
    Does not count variable declarations or LHS of assignments as reads.
    """
    if not node:
        return set()

    ntype = node['type']
    if ntype == 'Variable':
        return {node['value']}
    elif ntype == 'Literal':
        return set()
    elif ntype == 'Assignment':
        # Assignment: LHS is a write, RHS is a read.
        if len(node.get('children', [])) >= 2:
            return find_uses(node['children'][1])
        return set()
    elif ntype == 'VarDecl':
        # VarDecl: variable name is a write, initializer is a read.
        if node.get('children'):
            return find_uses(node['children'][0])
        return set()

    # Generic traversal for other nodes (BinaryExpr, CallExpr, etc.)
    uses = set()
    for child in node.get('children', []):
        uses |= find_uses(child)
    return uses


class DFGBuilder:
    def __init__(self):
        self.edges = []
        self.nodes = []  # We can capture which nodes have DFG relationships
        self.edge_counter = 0
        self.node_ids = set()

    def add_edge(self, source, target, var_name):
        self.edge_counter += 1
        edge_id = f"dfg_edge_{source}_{target}_{var_name}"
        
        # Avoid duplicate DFG edges
        for e in self.edges:
            if e['data']['source'] == source and e['data']['target'] == target and e['data']['label'] == var_name:
                return

        self.edges.append({
            'data': {
                'id': edge_id,
                'source': source,
                'target': target,
                'label': var_name,
                'relation': 'DFG'
            }
        })
        self.node_ids.add(source)
        self.node_ids.add(target)

    def build(self, ast_root):
        """
        Traces data flow through reaching definitions.
        returns: {nodes: [{data: {id, label}}], edges: [{data: {id, source, target, label}}]}
        """
        self.traverse(ast_root, {})
        
        # Build node elements for Cytoscape (using corresponding AST node details)
        cy_nodes = []
        
        def traverse_ast_details(node):
            if not node:
                return
            if node['id'] in self.node_ids:
                # Include this node in the DFG visualization
                node_type = node['type']
                label = node['label']
                if node_type == 'Assignment':
                    label = "="
                cy_nodes.append({
                    'data': {
                        'id': node['id'],
                        'label': f"{label}",
                        'type': node_type,
                        'line': node.get('line', '')
                    }
                })
            for child in node.get('children', []):
                traverse_ast_details(child)
                
        traverse_ast_details(ast_root)
        
        return {
            'nodes': cy_nodes,
            'edges': self.edges
        }

    def traverse(self, node, reaching_defs):
        """
        Recursively traces reaching definitions.
        reaching_defs: dict mapping variable name -> set of defining statement node IDs.
        Returns: updated reaching_defs.
        """
        if not node:
            return reaching_defs

        ntype = node['type']

        if ntype == 'Program':
            for child in node.get('children', []):
                self.traverse(child, {})
            return {}

        elif ntype == 'FunctionDecl':
            local_defs = {}
            # Parameters are definitions
            for child in node.get('children', []):
                if child['type'] == 'ParamDecl':
                    local_defs[child['value']] = {child['id']}
            
            # Traverse function body
            body_node = None
            for child in node.get('children', []):
                if child['type'] == 'CompoundStmt':
                    body_node = child
                    break
            if not body_node and node.get('children'):
                body_node = node['children'][-1]

            if body_node:
                self.traverse(body_node, local_defs)
            return {}

        elif ntype == 'CompoundStmt':
            for child in node.get('children', []):
                reaching_defs = self.traverse(child, reaching_defs)
            return reaching_defs

        elif ntype == 'VarDecl':
            # 1. Track reads in initializer
            uses = find_uses(node)
            for var in uses:
                for def_id in reaching_defs.get(var, []):
                    self.add_edge(def_id, node['id'], var)
            
            # 2. Add write definition
            reaching_defs[node['value']] = {node['id']}
            return reaching_defs

        elif ntype == 'Assignment':
            # 1. Track reads in RHS
            uses = find_uses(node)
            for var in uses:
                for def_id in reaching_defs.get(var, []):
                    self.add_edge(def_id, node['id'], var)
            
            # 2. Add write definition (LHS)
            lhs_node = node['children'][0] if node.get('children') else None
            if lhs_node:
                var_name = lhs_node['value']
                reaching_defs[var_name] = {node['id']}
            return reaching_defs

        elif ntype == 'IfStmt':
            # 1. Condition reads variables
            cond_node = node['children'][0] if node.get('children') else None
            uses = find_uses(cond_node)
            for var in uses:
                for def_id in reaching_defs.get(var, []):
                    self.add_edge(def_id, node['id'], var)

            # 2. Branches
            then_stmt = node['children'][1] if len(node.get('children', [])) >= 2 else None
            else_stmt = node['children'][2] if len(node.get('children', [])) >= 3 else None
            
            then_defs = self.traverse(then_stmt, dict(reaching_defs))
            else_defs = self.traverse(else_stmt, dict(reaching_defs)) if else_stmt else dict(reaching_defs)

            # Merge reaching definitions
            merged_defs = {}
            all_vars = set(then_defs.keys()) | set(else_defs.keys())
            for var in all_vars:
                merged_defs[var] = then_defs.get(var, set()) | else_defs.get(var, set())
            return merged_defs

        elif ntype in ('WhileStmt', 'DoWhileStmt'):
            cond_node = node['children'][0] if ntype == 'WhileStmt' else (node['children'][1] if len(node.get('children', [])) >= 2 else None)
            body_stmt = node['children'][1] if ntype == 'WhileStmt' else (node['children'][0] if node.get('children') else None)

            # Two pass analysis to capture loop-carried data dependencies
            # Pass 1: Find definitions in body
            body_defs_temp = self.traverse(body_stmt, dict(reaching_defs))
            
            # Pass 2: Merge loop definitions
            loop_defs = dict(reaching_defs)
            for var, defs in body_defs_temp.items():
                loop_defs[var] = loop_defs.get(var, set()) | defs

            # Connect condition reads using merged definitions
            uses = find_uses(cond_node)
            for var in uses:
                for def_id in loop_defs.get(var, []):
                    self.add_edge(def_id, node['id'], var)

            # Connect body reads using merged definitions
            self.traverse(body_stmt, loop_defs)
            return loop_defs

        elif ntype == 'ForStmt':
            init = node.get('init')
            cond = node.get('cond')
            post = node.get('post')
            body = node.get('body')

            # 1. Traverse init
            if init:
                reaching_defs = self.traverse(init, reaching_defs)

            # Two pass analysis for loop body and post-op
            temp_defs = dict(reaching_defs)
            if body:
                temp_defs = self.traverse(body, temp_defs)
            if post:
                temp_defs = self.traverse(post, temp_defs)

            # Merge loop definitions back
            loop_defs = dict(reaching_defs)
            for var, defs in temp_defs.items():
                loop_defs[var] = loop_defs.get(var, set()) | defs

            # Connect cond reads
            if cond:
                uses = find_uses(cond)
                for var in uses:
                    for def_id in loop_defs.get(var, []):
                        self.add_edge(def_id, node['id'], var)

            # Traverse body and post with loop-merged defs
            if body:
                self.traverse(body, loop_defs)
            if post:
                self.traverse(post, loop_defs)

            return loop_defs

        elif ntype == 'SwitchStmt':
            cond_node = node['children'][0] if node.get('children') else None
            uses = find_uses(cond_node)
            for var in uses:
                for def_id in reaching_defs.get(var, []):
                    self.add_edge(def_id, node['id'], var)

            body_stmt = node['children'][1] if len(node.get('children', [])) >= 2 else None
            if body_stmt:
                return self.traverse(body_stmt, reaching_defs)
            return reaching_defs

        elif ntype == 'ReturnStmt':
            uses = find_uses(node)
            for var in uses:
                for def_id in reaching_defs.get(var, []):
                    self.add_edge(def_id, node['id'], var)
            return reaching_defs

        elif ntype == 'CallExpr':
            uses = find_uses(node)
            for var in uses:
                for def_id in reaching_defs.get(var, []):
                    self.add_edge(def_id, node['id'], var)
            return reaching_defs

        # Fallback recursive traversal
        for child in node.get('children', []):
            reaching_defs = self.traverse(child, reaching_defs)
        return reaching_defs


def generate_dfg(ast_root):
    """
    Wrapper function to generate DFG nodes and edges.
    """
    builder = DFGBuilder()
    dfg_data = builder.build(ast_root)
    return dfg_data
