import re

# Token type regex definitions
TOKEN_RULES = [
    ('COMMENT_MULTI', r'\/\*[\s\S]*?\*\/'),
    ('COMMENT_SINGLE', r'\/\/[^\n]*'),
    ('NEWLINE', r'\n'),
    ('WHITESPACE', r'[ \t\r]+'),
    ('CONSTANT_STRING', r'"(?:\\.|[^\\"])*"'),
    ('CONSTANT_CHAR', r"'(?:\\.|[^\\'])'"),
    ('CONSTANT_HEX', r'\b0[xX][0-9a-fA-F]+\b'),
    ('CONSTANT_FLOAT', r'\b\d+\.\d+f?\b'),
    ('CONSTANT_INT', r'\b\d+\b'),
    ('KEYWORD', r'\b(int|float|double|char|void|if|else|while|do|for|switch|case|default|break|continue|return|struct|typedef|const|unsigned|signed|static|extern)\b'),
    ('IDENTIFIER', r'\b[a-zA-Z_][a-zA-Z0-9_]*\b'),
    ('OPERATOR', r'==|!=|<=|>=|&&|\|\||\+\+|--|\+=|-=|\*=|\/=|%=|=|\+|-|\*|\/|%|<|>|!|&|\||\^'),
    ('DELIMITER', r'[;,]'),
    ('SYMBOL', r'[\(\)\{\}\[\]]')
]

# Compile regular expressions
COMPILED_RULES = [(name, re.compile(pattern)) for name, pattern in TOKEN_RULES]

def tokenize(code):
    """
    Tokenizes C code into a list of token dictionaries.
    Filters out whitespace and comments but retains line/column tracking.
    """
    tokens = []
    line_num = 1
    line_start = 0
    pos = 0
    length = len(code)

    while pos < length:
        match = None
        for name, regex in COMPILED_RULES:
            match = regex.match(code, pos)
            if match:
                value = match.group(0)
                col_num = pos - line_start + 1

                if name == 'NEWLINE':
                    line_num += 1
                    line_start = pos + len(value)
                elif name == 'WHITESPACE':
                    # Just skip whitespace
                    pass
                elif name in ('COMMENT_SINGLE', 'COMMENT_MULTI'):
                    # Multi-line comments can contain newlines, so we must adjust line counts
                    newlines = value.count('\n')
                    if newlines > 0:
                        line_num += newlines
                        # Find the last newline inside the multi-line comment
                        last_newline_idx = value.rfind('\n')
                        line_start = pos + last_newline_idx + 1
                else:
                    # Map float/int/hex/string/char to CONSTANT
                    display_type = name
                    if name.startswith('CONSTANT_'):
                        display_type = 'CONSTANT'
                    
                    tokens.append({
                        'type': display_type,
                        'value': value,
                        'line': line_num,
                        'column': col_num
                    })
                
                pos += len(value)
                break
        
        if not match:
            # Lexical error: skip invalid character and report
            char = code[pos]
            col_num = pos - line_start + 1
            tokens.append({
                'type': 'ERROR',
                'value': char,
                'line': line_num,
                'column': col_num
            })
            pos += 1

    return tokens
