import re

def map_cfg_id_to_ast_id(cfg_id):
    """
    Helper to extract the original AST node ID from a CFG node ID.
    e.g. 'cfg_start_ast_5' -> 'ast_5'
         'cfg_cond_ast_10' -> 'ast_10'
         'cfg_ast_22'      -> 'ast_22'
    """
    if cfg_id.startswith("cfg_start_"):
        return cfg_id[len("cfg_start_"):]
    elif cfg_id.startswith("cfg_end_"):
        return cfg_id[len("cfg_end_"):]
    elif cfg_id.startswith("cfg_cond_"):
        return cfg_id[len("cfg_cond_"):]
    elif cfg_id.startswith("cfg_"):
        return cfg_id[len("cfg_"):]
    return cfg_id


def generate_cpg(ast_data, cfg_data, dfg_data):
    """
    Merges AST, CFG, and DFG representations into a single Code Property Graph (CPG).
    Uses the detailed AST nodes as the base, and overlays CFG and DFG edges on top.
    """
    # 1. Base Nodes are the detailed AST nodes
    cpg_nodes = list(ast_data['cytoscape']['nodes'])
    
    # 2. Base Edges are the AST parent-child edges
    cpg_edges = []
    for edge in ast_data['cytoscape']['edges']:
        cpg_edges.append({
            'data': {
                'id': edge['data']['id'],
                'source': edge['data']['source'],
                'target': edge['data']['target'],
                'label': '',
                'relation': 'AST'
            }
        })
        
    # 3. Mapped CFG Edges
    cfg_edge_counter = 0
    for edge in cfg_data['edges']:
        src = map_cfg_id_to_ast_id(edge['data']['source'])
        tgt = map_cfg_id_to_ast_id(edge['data']['target'])
        
        # Keep only valid mappings and avoid self-loops for cleanliness
        if src and tgt and src != tgt:
            cfg_edge_counter += 1
            lbl = edge['data'].get('label', '')
            cpg_edges.append({
                'data': {
                    'id': f"cpg_cfg_edge_{src}_{tgt}_{cfg_edge_counter}",
                    'source': src,
                    'target': tgt,
                    'label': lbl,
                    'relation': 'CFG'
                }
            })
            
    # 4. DFG Edges (already mapped on AST nodes)
    dfg_edge_counter = 0
    for edge in dfg_data['edges']:
        dfg_edge_counter += 1
        cpg_edges.append({
            'data': {
                'id': f"cpg_dfg_edge_{edge['data']['source']}_{edge['data']['target']}_{dfg_edge_counter}",
                'source': edge['data']['source'],
                'target': edge['data']['target'],
                'label': edge['data']['label'],
                'relation': 'DFG'
            }
        })
        
    return {
        'nodes': cpg_nodes,
        'edges': cpg_edges,
        'legend': [
            {'relation': 'AST', 'color': '#6c757d', 'style': 'solid', 'description': 'Abstract Syntax Tree Parent-Child relationship'},
            {'relation': 'CFG', 'color': '#28a745', 'style': 'dashed', 'description': 'Control Flow Graph execution path'},
            {'relation': 'DFG', 'color': '#8a2be2', 'style': 'dotted', 'description': 'Data Flow Graph variable dependency'}
        ]
    }
