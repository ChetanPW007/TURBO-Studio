from flask import Flask, request, jsonify, render_template
import sys
import os

# Ensure analyzer modules are importable
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from analyzer.tokenizer import tokenize
from analyzer.ast_generator import generate_ast
from analyzer.cfg_generator import generate_cfg
from analyzer.dfg_generator import generate_dfg
from analyzer.cpg_generator import generate_cpg

app = Flask(__name__)

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/analyze', methods=['POST'])
def analyze():
    try:
        data = request.get_json()
        if not data or 'code' not in data:
            return jsonify({'success': False, 'error': 'No C code provided'}), 400

        c_code = data['code']
        if not c_code.strip():
            return jsonify({'success': False, 'error': 'Provided C code is empty'}), 400

        # 1. Tokenize (Lexical Analysis)
        tokens = tokenize(c_code)
        
        # Check for lexical errors
        lexical_errors = [t for t in tokens if t['type'] == 'ERROR']
        if lexical_errors:
            error_details = ", ".join([f"'{err['value']}' at line {err['line']}, col {err['column']}" for err in lexical_errors[:3]])
            if len(lexical_errors) > 3:
                error_details += "... and more"
            return jsonify({
                'success': False, 
                'error': f"Lexical analysis error: Unrecognized characters: {error_details}"
            })

        # 2. Abstract Syntax Tree (AST)
        ast_data = generate_ast(tokens)
        ast_root = ast_data['tree']

        # 3. Control Flow Graph (CFG)
        cfg_data = generate_cfg(ast_root)

        # 4. Data Flow Graph (DFG)
        dfg_data = generate_dfg(ast_root)

        # 5. Code Property Graph (CPG)
        cpg_data = generate_cpg(ast_data, cfg_data, dfg_data)

        # Calculate Statistics
        lines_count = len([line for line in c_code.split('\n') if line.strip()])
        tokens_count = len([t for t in tokens if t['type'] != 'ERROR'])
        operators_count = len([t for t in tokens if t['type'] == 'OPERATOR'])
        
        # Extract unique variables
        variables = set()
        for t in tokens:
            if t['type'] == 'IDENTIFIER':
                # Check if it was declared or used as a variable
                variables.add(t['value'])
        # Filter out function names if any from variables
        # We can do this by looking at CallExpr and FunctionDecl values in AST
        func_names = set()
        def find_funcs(node):
            if not node:
                return
            if node['type'] in ('FunctionDecl', 'CallExpr'):
                func_names.add(node.get('value', ''))
            for child in node.get('children', []):
                find_funcs(child)
        find_funcs(ast_root)
        variables = variables - func_names
        
        # Traverse AST to count conditions, loops, etc.
        conditions_count = 0
        loops_count = 0
        
        def traverse_counts(node):
            nonlocal conditions_count, loops_count
            if not node:
                return
            ntype = node['type']
            if ntype in ('IfStmt', 'WhileStmt', 'DoWhileStmt', 'ForStmt', 'SwitchStmt'):
                conditions_count += 1
            if ntype in ('WhileStmt', 'DoWhileStmt', 'ForStmt'):
                loops_count += 1
            for child in node.get('children', []):
                traverse_counts(child)

        traverse_counts(ast_root)

        stats = {
            'lines': lines_count,
            'tokens': tokens_count,
            'variables': len(variables),
            'operators': operators_count,
            'conditions': conditions_count,
            'loops': loops_count,
            'ast_nodes': len(ast_data['cytoscape']['nodes']),
            'cfg_nodes': len(cfg_data['nodes']),
            'dfg_connections': len(dfg_data['edges'])
        }

        return jsonify({
            'success': True,
            'stats': stats,
            'tokens': tokens,
            'ast': ast_data,
            'cfg': cfg_data,
            'dfg': dfg_data,
            'cpg': cpg_data
        })

    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({
            'success': False,
            'error': f"Parser execution failed: {str(e)}"
        }), 500

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
