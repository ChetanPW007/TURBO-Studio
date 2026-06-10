def strip_parentheses(tokens):
    """Strips matching outer parentheses of a token list if they match fully."""
    while len(tokens) >= 3 and tokens[0]['type'] == 'SYMBOL' and tokens[0]['value'] == '(' and tokens[-1]['type'] == 'SYMBOL' and tokens[-1]['value'] == ')':
        depth = 0
        matched = True
        for i in range(len(tokens) - 1):
            t = tokens[i]
            if t['type'] == 'SYMBOL' and t['value'] == '(':
                depth += 1
            elif t['type'] == 'SYMBOL' and t['value'] == ')':
                depth -= 1
            if depth == 0 and i < len(tokens) - 2:
                matched = False
                break
        if matched:
            tokens = tokens[1:-1]
        else:
            break
    return tokens


class ASTParser:
    def __init__(self, tokens):
        self.tokens = tokens
        self.pos = 0
        self.node_counter = 0

    def peek(self, offset=0):
        idx = self.pos + offset
        if idx < len(self.tokens):
            return self.tokens[idx]
        return None

    def consume(self):
        t = self.peek()
        if t:
            self.pos += 1
        return t

    def get_id(self):
        self.node_counter += 1
        return f"ast_{self.node_counter}"

    def expect_value(self, type_, val):
        t = self.peek()
        if t and t['type'] == type_ and t['value'] == val:
            return self.consume()
        # Fallback or raise error
        return self.consume()

    def parse_program(self):
        """
        Parses a C program. Supports multiple global definitions/functions
        or a simple sequence of statements as a fallback.
        """
        children = []
        
        # If the program doesn't start with a function but rather arbitrary statements,
        # we will capture them under a dummy function node so compilation style parses are clean.
        is_statement_list = True
        
        # Look ahead: standard C program starts with a function or prototype
        # e.g., type identifier ( ...
        for i in range(min(5, len(self.tokens))):
            t = self.peek(i)
            if t and t['type'] == 'SYMBOL' and t['value'] == '(':
                # Likely a function!
                is_statement_list = False
                break

        if is_statement_list:
            # Parse everything as statements and return a dummy main FunctionDecl
            body_stmts = []
            while self.pos < len(self.tokens):
                stmt = self.parse_statement()
                if stmt:
                    body_stmts.append(stmt)
            
            node_id = self.get_id()
            dummy_main = {
                'id': node_id,
                'type': 'FunctionDecl',
                'label': 'int main()',
                'children': [
                    {
                        'id': self.get_id(),
                        'type': 'CompoundStmt',
                        'label': '{}',
                        'children': body_stmts,
                        'line': 1
                    }
                ],
                'line': 1,
                'value': 'main'
            }
            
            program_id = self.get_id()
            return {
                'id': program_id,
                'type': 'Program',
                'label': 'Program',
                'children': [dummy_main],
                'line': 1
            }

        # Otherwise, parse standard global structures
        while self.pos < len(self.tokens):
            t = self.peek()
            if not t:
                break
            
            # Check if function declaration: type name (
            if t['type'] == 'KEYWORD' and t['value'] in ('int', 'float', 'double', 'char', 'void'):
                next_t = self.peek(1)
                next_next_t = self.peek(2)
                if next_t and next_t['type'] == 'IDENTIFIER' and next_next_t and next_next_t['type'] == 'SYMBOL' and next_next_t['value'] == '(':
                    func = self.parse_function_decl()
                    if func:
                        children.append(func)
                else:
                    # Global variable declaration
                    var = self.parse_var_decl()
                    if var:
                        children.append(var)
            else:
                # Fallback: parse whatever statements
                stmt = self.parse_statement()
                if stmt:
                    children.append(stmt)

        program_id = self.get_id()
        return {
            'id': program_id,
            'type': 'Program',
            'label': 'Program',
            'children': children,
            'line': 1
        }

    def parse_function_decl(self):
        type_token = self.consume()  # type
        name_token = self.consume()  # name
        self.consume()  # '('

        params = []
        while self.pos < len(self.tokens):
            t = self.peek()
            if not t:
                break
            if t['type'] == 'SYMBOL' and t['value'] == ')':
                self.consume()  # ')'
                break
            if t['type'] == 'DELIMITER' and t['value'] == ',':
                self.consume()
                continue
            
            if t['type'] == 'KEYWORD':
                p_type = self.consume()
                p_name = self.consume()
                if p_name and p_name['type'] == 'IDENTIFIER':
                    params.append({
                        'id': self.get_id(),
                        'type': 'ParamDecl',
                        'label': f"{p_type['value']} {p_name['value']}",
                        'children': [],
                        'line': p_name['line'],
                        'value': p_name['value']
                    })
            else:
                # Syntax error fallback
                self.consume()

        body_node = self.parse_statement()

        node_id = self.get_id()
        children = params + ([body_node] if body_node else [])

        return {
            'id': node_id,
            'type': 'FunctionDecl',
            'label': f"{type_token['value']} {name_token['value']}()",
            'children': children,
            'line': type_token['line'],
            'value': name_token['value']
        }

    def parse_compound_stmt(self):
        start_t = self.consume()  # '{'
        children = []
        while self.pos < len(self.tokens):
            t = self.peek()
            if not t:
                break
            if t['type'] == 'SYMBOL' and t['value'] == '}':
                self.consume()  # '}'
                break
            stmt = self.parse_statement()
            if stmt:
                children.append(stmt)

        node_id = self.get_id()
        return {
            'id': node_id,
            'type': 'CompoundStmt',
            'label': '{}',
            'children': children,
            'line': start_t['line']
        }

    def parse_statement(self):
        t = self.peek()
        if not t:
            return None

        # Compound statement
        if t['type'] == 'SYMBOL' and t['value'] == '{':
            return self.parse_compound_stmt()

        # Keywords statement
        if t['type'] == 'KEYWORD':
            val = t['value']
            if val == 'if':
                return self.parse_if_stmt()
            elif val == 'while':
                return self.parse_while_stmt()
            elif val == 'do':
                return self.parse_do_while_stmt()
            elif val == 'for':
                return self.parse_for_stmt()
            elif val == 'switch':
                return self.parse_switch_stmt()
            elif val == 'case':
                return self.parse_case_stmt()
            elif val == 'default':
                return self.parse_default_stmt()
            elif val == 'return':
                return self.parse_return_stmt()
            elif val in ('break', 'continue'):
                node_id = self.get_id()
                self.consume()  # break/continue
                self.expect_value('DELIMITER', ';')
                return {
                    'id': node_id,
                    'type': 'JumpStmt',
                    'label': val,
                    'children': [],
                    'line': t['line']
                }
            elif val in ('int', 'float', 'double', 'char', 'void'):
                # Check if this is a variable declaration
                return self.parse_var_decl()

        # Default Statement: Assignment or Expression
        start_t = t
        expr_tokens = []
        while self.pos < len(self.tokens):
            curr = self.peek()
            if not curr:
                break
            if curr['type'] == 'DELIMITER' and curr['value'] == ';':
                self.consume()  # consume ';'
                break
            if curr['type'] == 'SYMBOL' and curr['value'] in ('{', '}'):
                # Don't consume compound braces
                break
            expr_tokens.append(self.consume())

        if not expr_tokens:
            return None

        # Parse assignments or expression statements
        # Check if it has an assignment operator '=' (but not at depth > 0 inside parentheses)
        assign_idx = -1
        depth = 0
        for idx, tk in enumerate(expr_tokens):
            if tk['type'] == 'SYMBOL' and tk['value'] == '(':
                depth += 1
            elif tk['type'] == 'SYMBOL' and tk['value'] == ')':
                depth -= 1
            elif depth == 0 and tk['type'] == 'OPERATOR' and tk['value'] == '=':
                assign_idx = idx
                break

        if assign_idx != -1:
            lhs_tokens = expr_tokens[:assign_idx]
            rhs_tokens = expr_tokens[assign_idx+1:]
            
            # Left Hand Side is variable (can be simple variable or pointer)
            lhs_repr = " ".join([tk['value'] for tk in lhs_tokens])
            lhs_node = {
                'id': self.get_id(),
                'type': 'Variable',
                'label': lhs_repr,
                'children': [],
                'line': start_t['line'],
                'value': lhs_repr
            }
            rhs_node = self.parse_expr_tokens(rhs_tokens, start_t['line'])
            
            node_id = self.get_id()
            children = [lhs_node]
            if rhs_node:
                children.append(rhs_node)
            return {
                'id': node_id,
                'type': 'Assignment',
                'label': '=',
                'children': children,
                'line': start_t['line']
            }
        
        # Otherwise, just general expression
        return self.parse_expr_tokens(expr_tokens, start_t['line'])

    def parse_var_decl(self):
        type_token = self.consume()  # type
        name_token = self.consume()  # name

        init_node = None
        t = self.peek()
        if t and t['type'] == 'OPERATOR' and t['value'] == '=':
            self.consume()  # '='
            expr_tokens = []
            while self.pos < len(self.tokens):
                curr = self.peek()
                if not curr:
                    break
                if curr['type'] == 'DELIMITER' and curr['value'] == ';':
                    self.consume()  # consume ';'
                    break
                if curr['type'] == 'SYMBOL' and curr['value'] in ('{', '}'):
                    break
                expr_tokens.append(self.consume())
            init_node = self.parse_expr_tokens(expr_tokens, name_token['line'])
        else:
            if self.peek() and self.peek()['type'] == 'DELIMITER' and self.peek()['value'] == ';':
                self.consume()

        node_id = self.get_id()
        children = [init_node] if init_node else []
        return {
            'id': node_id,
            'type': 'VarDecl',
            'label': f"{type_token['value']} {name_token['value']}",
            'children': children,
            'line': type_token['line'],
            'value': name_token['value']
        }

    def parse_if_stmt(self):
        if_token = self.consume()  # 'if'
        self.consume()  # '('
        
        # Accumulate condition tokens
        cond_tokens = []
        depth = 1
        while self.pos < len(self.tokens):
            t = self.consume()
            if t['type'] == 'SYMBOL' and t['value'] == '(':
                depth += 1
            elif t['type'] == 'SYMBOL' and t['value'] == ')':
                depth -= 1
                if depth == 0:
                    break
            cond_tokens.append(t)
            
        cond_node = self.parse_expr_tokens(cond_tokens, if_token['line'])
        
        then_stmt = self.parse_statement()
        else_stmt = None
        
        t = self.peek()
        if t and t['type'] == 'KEYWORD' and t['value'] == 'else':
            self.consume()  # 'else'
            else_stmt = self.parse_statement()
            
        node_id = self.get_id()
        children = []
        if cond_node:
            children.append(cond_node)
        if then_stmt:
            children.append(then_stmt)
        if else_stmt:
            children.append(else_stmt)
            
        return {
            'id': node_id,
            'type': 'IfStmt',
            'label': 'if',
            'children': children,
            'line': if_token['line']
        }

    def parse_while_stmt(self):
        while_token = self.consume()  # 'while'
        self.consume()  # '('
        
        cond_tokens = []
        depth = 1
        while self.pos < len(self.tokens):
            t = self.consume()
            if t['type'] == 'SYMBOL' and t['value'] == '(':
                depth += 1
            elif t['type'] == 'SYMBOL' and t['value'] == ')':
                depth -= 1
                if depth == 0:
                    break
            cond_tokens.append(t)
            
        cond_node = self.parse_expr_tokens(cond_tokens, while_token['line'])
        body_stmt = self.parse_statement()
        
        node_id = self.get_id()
        children = []
        if cond_node:
            children.append(cond_node)
        if body_stmt:
            children.append(body_stmt)
            
        return {
            'id': node_id,
            'type': 'WhileStmt',
            'label': 'while',
            'children': children,
            'line': while_token['line']
        }

    def parse_do_while_stmt(self):
        do_token = self.consume()  # 'do'
        body_stmt = self.parse_statement()
        
        self.consume()  # 'while'
        self.consume()  # '('
        
        cond_tokens = []
        depth = 1
        while self.pos < len(self.tokens):
            t = self.consume()
            if t['type'] == 'SYMBOL' and t['value'] == '(':
                depth += 1
            elif t['type'] == 'SYMBOL' and t['value'] == ')':
                depth -= 1
                if depth == 0:
                    break
            cond_tokens.append(t)
            
        cond_node = self.parse_expr_tokens(cond_tokens, do_token['line'])
        if self.peek() and self.peek()['type'] == 'DELIMITER' and self.peek()['value'] == ';':
            self.consume()  # ';'
            
        node_id = self.get_id()
        children = []
        if body_stmt:
            children.append(body_stmt)
        if cond_node:
            children.append(cond_node)
            
        return {
            'id': node_id,
            'type': 'DoWhileStmt',
            'label': 'do-while',
            'children': children,
            'line': do_token['line']
        }

    def parse_for_stmt(self):
        for_token = self.consume()  # 'for'
        self.consume()  # '('
        
        # Read Init
        init_tokens = []
        while self.pos < len(self.tokens):
            t = self.consume()
            if t['type'] == 'DELIMITER' and t['value'] == ';':
                break
            init_tokens.append(t)
            
        # Read Cond
        cond_tokens = []
        while self.pos < len(self.tokens):
            t = self.consume()
            if t['type'] == 'DELIMITER' and t['value'] == ';':
                break
            cond_tokens.append(t)
            
        # Read Post
        post_tokens = []
        depth = 1
        while self.pos < len(self.tokens):
            t = self.consume()
            if t['type'] == 'SYMBOL' and t['value'] == '(':
                depth += 1
            elif t['type'] == 'SYMBOL' and t['value'] == ')':
                depth -= 1
                if depth == 0:
                    break
            post_tokens.append(t)

        init_node = self.parse_expr_tokens(init_tokens, for_token['line']) if init_tokens else None
        cond_node = self.parse_expr_tokens(cond_tokens, for_token['line']) if cond_tokens else None
        post_node = self.parse_expr_tokens(post_tokens, for_token['line']) if post_tokens else None
        
        body_stmt = self.parse_statement()
        
        node_id = self.get_id()
        children = []
        # Group them clearly under for header
        for node in (init_node, cond_node, post_node, body_stmt):
            if node:
                children.append(node)
                
        return {
            'id': node_id,
            'type': 'ForStmt',
            'label': 'for',
            'children': children,
            'line': for_token['line'],
            'init': init_node,
            'cond': cond_node,
            'post': post_node,
            'body': body_stmt
        }

    def parse_switch_stmt(self):
        switch_token = self.consume()  # 'switch'
        self.consume()  # '('
        
        cond_tokens = []
        depth = 1
        while self.pos < len(self.tokens):
            t = self.consume()
            if t['type'] == 'SYMBOL' and t['value'] == '(':
                depth += 1
            elif t['type'] == 'SYMBOL' and t['value'] == ')':
                depth -= 1
                if depth == 0:
                    break
            cond_tokens.append(t)
            
        cond_node = self.parse_expr_tokens(cond_tokens, switch_token['line'])
        body_stmt = self.parse_statement()
        
        node_id = self.get_id()
        children = []
        if cond_node:
            children.append(cond_node)
        if body_stmt:
            children.append(body_stmt)
            
        return {
            'id': node_id,
            'type': 'SwitchStmt',
            'label': 'switch',
            'children': children,
            'line': switch_token['line']
        }

    def parse_case_stmt(self):
        case_token = self.consume()  # 'case'
        val_tokens = []
        while self.pos < len(self.tokens):
            t = self.peek()
            if not t:
                break
            if t['type'] == 'DELIMITER' and t['value'] == ':':
                self.consume()
                break
            val_tokens.append(self.consume())
            
        val_str = " ".join([tk['value'] for tk in val_tokens])
        node_id = self.get_id()
        return {
            'id': node_id,
            'type': 'CaseLabel',
            'label': f"case {val_str}",
            'children': [],
            'line': case_token['line'],
            'value': val_str
        }

    def parse_default_stmt(self):
        def_token = self.consume()  # 'default'
        self.expect_value('DELIMITER', ':')
        node_id = self.get_id()
        return {
            'id': node_id,
            'type': 'DefaultLabel',
            'label': 'default',
            'children': [],
            'line': def_token['line']
        }

    def parse_return_stmt(self):
        ret_token = self.consume()  # 'return'
        expr_tokens = []
        while self.pos < len(self.tokens):
            t = self.peek()
            if not t:
                break
            if t['type'] == 'DELIMITER' and t['value'] == ';':
                self.consume()
                break
            expr_tokens.append(self.consume())
            
        expr_node = self.parse_expr_tokens(expr_tokens, ret_token['line']) if expr_tokens else None
        
        node_id = self.get_id()
        children = [expr_node] if expr_node else []
        return {
            'id': node_id,
            'type': 'ReturnStmt',
            'label': 'return',
            'children': children,
            'line': ret_token['line']
        }

    def parse_expr_tokens(self, tokens, line):
        if not tokens:
            return None

        tokens = strip_parentheses(tokens)
        if not tokens:
            return None

        # Check for function call expression: id ( ... )
        if len(tokens) >= 3 and tokens[0]['type'] == 'IDENTIFIER' and tokens[1]['type'] == 'SYMBOL' and tokens[1]['value'] == '(' and tokens[-1]['type'] == 'SYMBOL' and tokens[-1]['value'] == ')':
            depth = 0
            is_call = True
            for i in range(1, len(tokens)):
                t = tokens[i]
                if t['type'] == 'SYMBOL' and t['value'] == '(':
                    depth += 1
                elif t['type'] == 'SYMBOL' and t['value'] == ')':
                    depth -= 1
                if depth == 0 and i < len(tokens) - 1:
                    is_call = False
                    break
            if is_call:
                func_name = tokens[0]['value']
                args = []
                arg_tokens = []
                depth = 0
                for i in range(2, len(tokens) - 1):
                    t = tokens[i]
                    if t['type'] == 'SYMBOL' and t['value'] == '(':
                        depth += 1
                    elif t['type'] == 'SYMBOL' and t['value'] == ')':
                        depth -= 1
                    
                    if depth == 0 and t['type'] == 'DELIMITER' and t['value'] == ',':
                        if arg_tokens:
                            args.append(self.parse_expr_tokens(arg_tokens, line))
                            arg_tokens = []
                    else:
                        arg_tokens.append(t)
                if arg_tokens:
                    args.append(self.parse_expr_tokens(arg_tokens, line))
                
                node_id = self.get_id()
                return {
                    'id': node_id,
                    'type': 'CallExpr',
                    'label': f"{func_name}()",
                    'children': [a for a in args if a],
                    'line': line,
                    'value': func_name
                }

        # Operators to split by, ordered by priority (splitting by lowest priority first)
        operators_by_precedence = [
            ['||'],
            ['&&'],
            ['==', '!='],
            ['<', '>', '<=', '>='],
            ['+', '-'],
            ['*', '/', '%']
        ]

        for op_group in operators_by_precedence:
            depth = 0
            for i in range(len(tokens) - 1, -1, -1):
                t = tokens[i]
                if t['type'] == 'SYMBOL' and t['value'] == ')':
                    depth += 1
                elif t['type'] == 'SYMBOL' and t['value'] == '(':
                    depth -= 1

                if depth == 0 and t['type'] == 'OPERATOR' and t['value'] in op_group:
                    left_tokens = tokens[:i]
                    right_tokens = tokens[i+1:]
                    left_node = self.parse_expr_tokens(left_tokens, line)
                    right_node = self.parse_expr_tokens(right_tokens, line)

                    node_id = self.get_id()
                    children = []
                    if left_node:
                        children.append(left_node)
                    if right_node:
                        children.append(right_node)
                    return {
                        'id': node_id,
                        'type': 'BinaryExpr',
                        'label': t['value'],
                        'children': children,
                        'line': line,
                        'value': t['value']
                    }

        # Base case: single token
        if len(tokens) == 1:
            t = tokens[0]
            node_id = self.get_id()
            return {
                'id': node_id,
                'type': 'Literal' if t['type'] == 'CONSTANT' else 'Variable',
                'label': t['value'],
                'children': [],
                'line': line,
                'value': t['value']
            }

        # Unary operations or simple fallback
        node_id = self.get_id()
        repr_str = " ".join([tk['value'] for tk in tokens])
        return {
            'id': node_id,
            'type': 'Expr',
            'label': repr_str,
            'children': [],
            'line': line,
            'value': repr_str
        }


def generate_ast(tokens):
    """
    Parses a flat list of tokens and returns the AST root node,
    along with Cytoscape node and edge representations.
    """
    parser = ASTParser(tokens)
    root = parser.parse_program()
    
    cy_nodes = []
    cy_edges = []
    
    def traverse(node, parent_id=None):
        if not node:
            return
        
        # Generate node label for Cytoscape representation
        node_type = node['type']
        label = node['label']
        
        if node_type in ('Literal', 'Variable'):
            node_label = label
        elif node_type == 'CompoundStmt':
            node_label = '{} block'
        else:
            node_label = f"{label}"
            
        cy_nodes.append({
            'data': {
                'id': node['id'],
                'label': node_label,
                'type': node_type,
                'line': node.get('line', '')
            }
        })
        
        if parent_id:
            cy_edges.append({
                'data': {
                    'id': f"ast_edge_{parent_id}_{node['id']}",
                    'source': parent_id,
                    'target': node['id'],
                    'relation': 'AST'
                }
            })
            
        for child in node.get('children', []):
            traverse(child, node['id'])
            
    traverse(root)
    
    return {
        'tree': root,
        'cytoscape': {
            'nodes': cy_nodes,
            'edges': cy_edges
        }
    }
