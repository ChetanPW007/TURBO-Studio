class CFGBuilder:
    def __init__(self):
        self.nodes = []
        self.edges = []
        self.node_counter = 0
        self.current_function_end = None
        self.loop_starts = []  # Stack for continue target: (node_id)
        self.loop_ends = []    # Stack for break target exits list: (list of exit tuples)
        self.switch_conds = [] # Stack for switch conditions: (switch_cond_id)

    def new_node_id(self, prefix="cfg"):
        self.node_counter += 1
        return f"{prefix}_{self.node_counter}"

    def add_node(self, id_, label, type_, line=""):
        self.nodes.append({
            'data': {
                'id': id_,
                'label': label,
                'type': type_,
                'line': line
            }
        })

    def add_edge(self, source, target, label=None):
        edge_id = f"cfg_edge_{source}_{target}"
        # Avoid duplicate edges
        for e in self.edges:
            if e['data']['source'] == source and e['data']['target'] == target:
                if label:
                    e['data']['label'] = label
                return
        
        self.edges.append({
            'data': {
                'id': edge_id,
                'source': source,
                'target': target,
                'label': label or ""
            }
        })

    def get_entry_cfg_id(self, ast_node):
        """Finds the entry CFG node ID for any given AST node."""
        if not ast_node:
            return None
        
        ntype = ast_node['type']
        if ntype == 'CompoundStmt':
            valid_children = [c for c in ast_node.get('children', []) if c['type'] != 'ParamDecl']
            if valid_children:
                return self.get_entry_cfg_id(valid_children[0])
            return None
        elif ntype == 'ForStmt':
            init = ast_node.get('init')
            if init:
                return self.get_entry_cfg_id(init)
            return f"cfg_cond_{ast_node['id']}"
        elif ntype in ('IfStmt', 'WhileStmt', 'SwitchStmt'):
            return f"cfg_cond_{ast_node['id']}"
        elif ntype == 'DoWhileStmt':
            body = ast_node.get('children', [None])[0]
            if body:
                return self.get_entry_cfg_id(body)
            return f"cfg_cond_{ast_node['id']}"
        
        # Default simple statement ID format
        return f"cfg_{ast_node['id']}"

    def build(self, ast_root):
        """Constructs the CFG from the AST root."""
        self.traverse(ast_root, [])
        return {
            'nodes': self.nodes,
            'edges': self.edges
        }

    def traverse(self, node, incoming_exits, edge_label=None):
        """
        Recursively traverses AST node to generate CFG nodes and link them.
        incoming_exits: list of tuples (node_id, exit_label) representing paths flowing in.
        Returns: list of tuples (node_id, exit_label) representing paths flowing out.
        """
        if not node:
            return incoming_exits

        ntype = node['type']

        if ntype == 'Program':
            for child in node.get('children', []):
                self.traverse(child, [])
            return []

        elif ntype == 'FunctionDecl':
            start_id = f"cfg_start_{node['id']}"
            end_id = f"cfg_end_{node['id']}"
            
            self.add_node(start_id, f"Start: {node['value']}", 'Start', node.get('line', ''))
            self.add_node(end_id, f"End: {node['value']}", 'End', node.get('line', ''))
            
            self.current_function_end = end_id
            
            # Find function body
            body_node = None
            for child in node.get('children', []):
                if child['type'] == 'CompoundStmt':
                    body_node = child
                    break
            
            if not body_node and node.get('children'):
                body_node = node['children'][-1]
                
            if body_node:
                exits = self.traverse(body_node, [(start_id, None)])
                for exit_id, lbl in exits:
                    self.add_edge(exit_id, end_id, lbl)
            else:
                self.add_edge(start_id, end_id)
                
            self.current_function_end = None
            return []

        elif ntype == 'CompoundStmt':
            current_exits = incoming_exits
            is_first = True
            for child in node.get('children', []):
                if child['type'] == 'ParamDecl':
                    continue
                current_exits = self.traverse(child, current_exits, edge_label if is_first else None)
                is_first = False
            return current_exits

        elif ntype in ('VarDecl', 'Assignment', 'CallExpr', 'ReturnStmt', 'JumpStmt'):
            node_id = f"cfg_{node['id']}"
            
            # Reconstruct pretty labels for CFG
            if ntype == 'VarDecl':
                label = f"int {node['value']}"
                if node.get('children'):
                    label = f"int {node['value']} = {node['children'][0]['label']}"
            elif ntype == 'Assignment':
                lhs = node['children'][0]['label'] if len(node.get('children', [])) >= 1 else "var"
                rhs = node['children'][1]['label'] if len(node.get('children', [])) >= 2 else "expr"
                label = f"{lhs} = {rhs}"
            elif ntype == 'ReturnStmt':
                val = node['children'][0]['label'] if node.get('children') else ""
                label = f"return {val}".strip()
            elif ntype == 'CallExpr':
                label = f"{node['label']}"
            else:
                label = f"{node['label']}"

            self.add_node(node_id, label, 'Statement', node.get('line', ''))

            # Link incoming exits to this node
            for src_id, lbl in incoming_exits:
                self.add_edge(src_id, node_id, edge_label or lbl)

            # Jump Statement behavior
            if ntype == 'ReturnStmt':
                if self.current_function_end:
                    self.add_edge(node_id, self.current_function_end)
                return []
            
            elif ntype == 'JumpStmt':
                if node['label'] == 'break':
                    if self.loop_ends:
                        self.loop_ends[-1].append((node_id, None))
                elif node['label'] == 'continue':
                    if self.loop_starts:
                        self.add_edge(node_id, self.loop_starts[-1])
                return []

            return [(node_id, None)]

        elif ntype == 'IfStmt':
            cond_node = node['children'][0] if node.get('children') else None
            cond_id = f"cfg_cond_{node['id']}"
            cond_label = f"if ({cond_node['label']})" if cond_node else "if (cond)"
            
            self.add_node(cond_id, cond_label, 'Condition', node.get('line', ''))

            # Connect incoming to cond
            for src_id, lbl in incoming_exits:
                self.add_edge(src_id, cond_id, edge_label or lbl)

            # True branch
            then_stmt = node['children'][1] if len(node.get('children', [])) >= 2 else None
            then_exits = []
            if then_stmt:
                then_exits = self.traverse(then_stmt, [(cond_id, "True")])
            else:
                then_exits = [(cond_id, "True")]

            # False branch
            else_stmt = node['children'][2] if len(node.get('children', [])) >= 3 else None
            else_exits = []
            if else_stmt:
                else_exits = self.traverse(else_stmt, [(cond_id, "False")])
            else:
                else_exits = [(cond_id, "False")]

            return then_exits + else_exits

        elif ntype == 'WhileStmt':
            cond_node = node['children'][0] if node.get('children') else None
            cond_id = f"cfg_cond_{node['id']}"
            cond_label = f"while ({cond_node['label']})" if cond_node else "while (cond)"
            
            self.add_node(cond_id, cond_label, 'Condition', node.get('line', ''))

            # Connect incoming to cond
            for src_id, lbl in incoming_exits:
                self.add_edge(src_id, cond_id, edge_label or lbl)

            # Setup loop environment
            self.loop_starts.append(cond_id)
            break_exits = []
            self.loop_ends.append(break_exits)

            body_stmt = node['children'][1] if len(node.get('children', [])) >= 2 else None
            if body_stmt:
                body_exits = self.traverse(body_stmt, [(cond_id, "True")])
                for src_id, lbl in body_exits:
                    self.add_edge(src_id, cond_id, lbl)

            self.loop_starts.pop()
            self.loop_ends.pop()

            return [(cond_id, "False")] + break_exits

        elif ntype == 'DoWhileStmt':
            body_stmt = node['children'][0] if node.get('children') else None
            cond_node = node['children'][1] if len(node.get('children', [])) >= 2 else None
            
            cond_id = f"cfg_cond_{node['id']}"
            cond_label = f"while ({cond_node['label']})" if cond_node else "while (cond)"
            self.add_node(cond_id, cond_label, 'Condition', node.get('line', ''))

            # Setup loop environment
            self.loop_starts.append(cond_id)
            break_exits = []
            self.loop_ends.append(break_exits)

            # Traverse body first
            body_exits = self.traverse(body_stmt, incoming_exits, edge_label)
            
            # Connect body exits to condition
            for src_id, lbl in body_exits:
                self.add_edge(src_id, cond_id, lbl)

            # Loop back to body entry if true
            body_entry_id = self.get_entry_cfg_id(body_stmt)
            if body_entry_id:
                self.add_edge(cond_id, body_entry_id, "True")

            self.loop_starts.pop()
            self.loop_ends.pop()

            return [(cond_id, "False")] + break_exits

        elif ntype == 'ForStmt':
            init = node.get('init')
            cond = node.get('cond')
            post = node.get('post')
            body = node.get('body')

            # 1. Initialize
            if init:
                init_exits = self.traverse(init, incoming_exits, edge_label)
            else:
                init_exits = incoming_exits

            # 2. Condition Node
            cond_id = f"cfg_cond_{node['id']}"
            cond_label = f"for cond: {cond['label']}" if cond else "for (cond)"
            self.add_node(cond_id, cond_label, 'Condition', node.get('line', ''))
            
            # Connect init exits to cond
            for src_id, lbl in init_exits:
                self.add_edge(src_id, cond_id, lbl)

            # 3. Post (increment) Node
            post_id = None
            if post:
                post_id = f"cfg_post_{node['id']}"
                self.add_node(post_id, f"for post: {post['label']}", 'Statement', node.get('line', ''))
                self.add_edge(post_id, cond_id)
                continue_target = post_id
            else:
                continue_target = cond_id

            # Setup loop environment
            self.loop_starts.append(continue_target)
            break_exits = []
            self.loop_ends.append(break_exits)

            # 4. Body
            if body:
                body_exits = self.traverse(body, [(cond_id, "True")])
                for src_id, lbl in body_exits:
                    self.add_edge(src_id, continue_target, lbl)

            self.loop_starts.pop()
            self.loop_ends.pop()

            return [(cond_id, "False")] + break_exits

        elif ntype == 'SwitchStmt':
            cond_node = node['children'][0] if node.get('children') else None
            cond_id = f"cfg_cond_{node['id']}"
            cond_label = f"switch ({cond_node['label']})" if cond_node else "switch (cond)"
            self.add_node(cond_id, cond_label, 'Condition', node.get('line', ''))

            # Connect incoming to cond
            for src_id, lbl in incoming_exits:
                self.add_edge(src_id, cond_id, edge_label or lbl)

            # Setup switch environment for break
            break_exits = []
            self.loop_ends.append(break_exits)
            self.switch_conds.append(cond_id)

            body_stmt = node['children'][1] if len(node.get('children', [])) >= 2 else None
            
            # We will traverse the switch body. To handle case fallthrough and case conditions:
            # We pass down the cond_id to case labels inside
            body_exits = self.traverse(body_stmt, [])

            self.loop_ends.pop()
            self.switch_conds.pop()

            # The exits are any remaining body exits + break exits
            return body_exits + break_exits

        elif ntype in ('CaseLabel', 'DefaultLabel'):
            node_id = f"cfg_{node['id']}"
            self.add_node(node_id, node['label'], 'Statement', node.get('line', ''))

            # Connect current switch condition to this case
            if self.switch_conds:
                self.add_edge(self.switch_conds[-1], node_id, node['label'])

            # Case labels also fall through from incoming exits (previous cases)
            for src_id, lbl in incoming_exits:
                self.add_edge(src_id, node_id, lbl)

            return [(node_id, None)]

        # Fallback for expressions or literals (should not be standalone CFG nodes)
        return incoming_exits


def generate_cfg(ast_root):
    """
    Wrapper function that generates the control flow graph elements.
    """
    builder = CFGBuilder()
    cfg_data = builder.build(ast_root)
    return cfg_data
