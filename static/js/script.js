// Global State Object
const state = {
    theme: 'dark', // 'dark' or 'light'
    analysisData: null,
    graphs: {
        ast: null,
        cfg: null,
        dfg: null,
        cpg: null
    }
};

// Predefined C Sample Programs
const SAMPLES = {
    math: `// Simple C Math Program
int main() {
    int a = 12;
    int b = 3;
    int sum = a + b;
    int diff = a - b;
    int prod = a * b;
    int quot = a / b;
    return prod;
}`,
    if_else: `// Maximum Evaluator (If-Else Branching)
int max(int x, int y) {
    int result;
    if (x > y) {
        result = x;
    } else {
        result = y;
    }
    return result;
}`,
    loop: `// Summation (For Loop)
int sum(int n) {
    int total = 0;
    for (int i = 1; i <= n; i = i + 1) {
        total = total + i;
    }
    return total;
}`,
    loop_nested: `// Nested Loops
int main() {
    int sum = 0;
    int limit = 5;
    for (int i = 0; i < limit; i = i + 1) {
        for (int j = 0; j < limit; j = j + 1) {
            sum = sum + i * j;
        }
    }
    return sum;
}`,
    switch_case: `// Grade Evaluator (Switch-Case)
int getGrade(int score) {
    int status = 0;
    switch (score) {
        case 5:
            status = 100;
            break;
        case 4:
            status = 80;
            break;
        case 3:
            status = 60;
            break;
        default:
            status = 40;
    }
    return status;
}`
};

// Initialize Application once DOM is loaded
document.addEventListener('DOMContentLoaded', () => {
    initTheme();
    initEventListeners();
    loadSampleCode('math');
});

// Theme Manager (Light/Dark mode)
function initTheme() {
    const savedTheme = localStorage.getItem('theme');
    const systemPrefersLight = window.matchMedia('(prefers-color-scheme: light)').matches;
    
    if (savedTheme) {
        state.theme = savedTheme;
    } else if (systemPrefersLight) {
        state.theme = 'light';
    } else {
        state.theme = 'dark';
    }

    applyTheme();
    
    const themeSwitch = document.getElementById('themeToggleSwitch');
    if (themeSwitch) {
        themeSwitch.checked = (state.theme === 'dark');
    }
}

function applyTheme() {
    document.documentElement.setAttribute('data-bs-theme', state.theme);
    localStorage.setItem('theme', state.theme);
    
    // Refresh styles for any active Cytoscape graph
    Object.keys(state.graphs).forEach(key => {
        if (state.graphs[key]) {
            state.graphs[key].style(getCytoscapeStyle(key));
        }
    });
}

function toggleTheme() {
    state.theme = (state.theme === 'dark') ? 'light' : 'dark';
    applyTheme();
}

// Event Listeners Setup
function initEventListeners() {
    // Theme Toggle Switch
    const themeSwitch = document.getElementById('themeToggleSwitch');
    if (themeSwitch) {
        themeSwitch.addEventListener('change', toggleTheme);
    }

    // Sidebar Tab Switching Links
    const sidebarTabs = document.querySelectorAll('#mainSidebarTabs button');
    sidebarTabs.forEach(button => {
        button.addEventListener('click', (e) => {
            // Deactivate all nav buttons and tabs
            sidebarTabs.forEach(btn => btn.classList.remove('active'));
            button.classList.add('active');

            const targetId = button.getAttribute('data-bs-target');
            const tabPanels = document.querySelectorAll('.tab-content .tab-pane');
            tabPanels.forEach(panel => {
                panel.classList.remove('show', 'active');
            });

            const targetPanel = document.querySelector(targetId);
            if (targetPanel) {
                targetPanel.classList.add('show', 'active');
            }

            // Important: Cytoscape needs a resize/fit redraw on tab activation!
            const graphKey = targetId.replace('#panel-', '');
            if (state.graphs[graphKey]) {
                setTimeout(() => {
                    state.graphs[graphKey].resize();
                    state.graphs[graphKey].fit();
                }, 150);
            }
        });
    });

    // Analyze button
    const btnAnalyze = document.getElementById('btnAnalyze');
    if (btnAnalyze) {
        btnAnalyze.addEventListener('click', submitCodeAnalysis);
    }

    // Clear button
    const btnClear = document.getElementById('btnClear');
    if (btnClear) {
        btnClear.addEventListener('click', clearCodeEditor);
    }

    // Token Search Filter
    const tokenSearchInput = document.getElementById('tokenSearchInput');
    if (tokenSearchInput) {
        tokenSearchInput.addEventListener('input', filterTokensTable);
    }

    // CPG Visibility Layer Toggles
    const layerToggles = document.querySelectorAll('.cpg-layer-toggle');
    layerToggles.forEach(toggle => {
        toggle.addEventListener('change', () => {
            const relation = toggle.getAttribute('data-relation');
            const isVisible = toggle.checked;
            toggleCPGRelations(relation, isVisible);
        });
    });
}

// Editor Code Management
function loadSampleCode(key) {
    const codeArea = document.getElementById('cCodeTextarea');
    if (codeArea && SAMPLES[key]) {
        codeArea.value = SAMPLES[key];
    }
}

function clearCodeEditor() {
    const codeArea = document.getElementById('cCodeTextarea');
    if (codeArea) {
        codeArea.value = '';
    }
}

// POST API static analyzer request
async function submitCodeAnalysis() {
    const codeArea = document.getElementById('cCodeTextarea');
    if (!codeArea) return;

    const code = codeArea.value;
    if (!code.trim()) {
        alert("Please enter some C code first.");
        return;
    }

    // Show Loader
    const loadingOverlay = document.getElementById('loadingOverlay');
    loadingOverlay.classList.remove('d-none');

    // Update status to analyzing
    updateStatusIndicator('analyzing', 'Analyzing code...');

    try {
        const response = await fetch('/analyze', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({ code: code })
        });

        const data = await response.json();

        if (data.success) {
            state.analysisData = data;
            
            // 1. Update stats panel
            updateStatsDashboard(data.stats);
            
            // 2. Populate tokens table
            populateTokensTable(data.tokens);
            
            // 3. Format JSON tree
            displayAstJson(data.ast.tree);
            
            // 4. Render Cytoscape.js canvases
            renderAstGraph(data.ast.cytoscape);
            renderCfgGraph(data.cfg);
            renderDfgGraph(data.dfg);
            renderCpgGraph(data.cpg);

            // Hide instruction alert if still present
            const alertBox = document.getElementById('dashboardAlert');
            if (alertBox) alertBox.classList.add('d-none');

            // Success feedback
            updateStatusIndicator('success', 'Analysis Completed');
        } else {
            updateStatusIndicator('error', 'Error Occurred');
            alert("Analysis Failed: " + data.error);
        }
    } catch (err) {
        updateStatusIndicator('error', 'Network Error');
        alert("Server Error: " + err.message);
    } finally {
        // Hide Loader
        loadingOverlay.classList.add('d-none');
    }
}

// UI Status Indicator Update
function updateStatusIndicator(status, message) {
    const dot = document.querySelector('#statusIndicator .status-dot');
    const text = document.querySelector('#statusIndicator .status-text');
    
    if (!dot || !text) return;
    
    // Reset classes
    dot.className = 'status-dot';
    text.innerText = message;
    
    if (status === 'analyzing') {
        dot.classList.add('bg-warning');
    } else if (status === 'success') {
        dot.classList.add('bg-success');
    } else if (status === 'error') {
        dot.classList.add('bg-danger');
    } else {
        dot.classList.add('bg-secondary');
    }
}

// Statistics Updates
function updateStatsDashboard(stats) {
    document.getElementById('stat-lines').innerText = stats.lines;
    document.getElementById('stat-tokens').innerText = stats.tokens;
    document.getElementById('stat-variables').innerText = stats.variables;
    document.getElementById('stat-operators').innerText = stats.operators;
    document.getElementById('stat-conditions').innerText = stats.conditions;
    document.getElementById('stat-loops').innerText = stats.loops;
    document.getElementById('stat-ast-nodes').innerText = stats.ast_nodes;
    document.getElementById('stat-cfg-nodes').innerText = stats.cfg_nodes;
    document.getElementById('stat-dfg-connections').innerText = stats.dfg_connections;
}

// Token Table Populator
function populateTokensTable(tokens) {
    const tbody = document.getElementById('tokensTableBody');
    if (!tbody) return;

    tbody.innerHTML = '';
    
    if (tokens.length === 0) {
        tbody.innerHTML = `<tr><td colspan="4" class="text-center py-5">No tokens generated.</td></tr>`;
        return;
    }

    tokens.forEach((t, idx) => {
        const tr = document.createElement('tr');
        tr.innerHTML = `
            <td class="font-monospace text-secondary">${idx + 1}</td>
            <td class="font-monospace text-secondary">${t.line}:${t.column}</td>
            <td class="font-monospace fw-semibold">${escapeHtml(t.value)}</td>
            <td><span class="badge badge-token ${t.type}">${t.type}</span></td>
        `;
        tbody.appendChild(tr);
    });

    // Reset filter search box
    document.getElementById('tokenSearchInput').value = '';
}

function filterTokensTable(e) {
    const query = e.target.value.toLowerCase();
    const rows = document.querySelectorAll('#tokensTableBody tr');
    
    rows.forEach(row => {
        const cells = row.querySelectorAll('td');
        if (cells.length < 4) return;
        
        const val = cells[2].innerText.toLowerCase();
        const type = cells[3].innerText.toLowerCase();
        
        if (val.includes(query) || type.includes(query)) {
            row.style.display = '';
        } else {
            row.style.display = 'none';
        }
    });
}

// Format and Display AST JSON Tree
function displayAstJson(tree) {
    const container = document.getElementById('astJsonView');
    if (container) {
        container.innerText = JSON.stringify(tree, null, 2);
    }
}

// Helper to escape HTML characters
function escapeHtml(str) {
    return str
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#039;");
}

// --- Cytoscape Graph Custom Styles & Visualizers ---

function getCytoscapeStyle(graphType) {
    const isDark = (state.theme === 'dark');
    const labelColor = isDark ? '#f8fafc' : '#0f172a';
    const nodeBorderColor = isDark ? '#334155' : '#cbd5e1';
    
    // Core stylesheet common to all graphs
    let styles = [
        {
            selector: 'node',
            style: {
                'content': 'data(label)',
                'text-valign': 'center',
                'text-halign': 'center',
                'color': labelColor,
                'font-size': '10px',
                'font-family': 'Outfit, sans-serif',
                'font-weight': '500',
                'background-color': isDark ? '#1e293b' : '#f1f5f9',
                'border-width': '1px',
                'border-color': nodeBorderColor,
                'width': '65px',
                'height': '35px',
                'text-wrap': 'wrap',
                'text-max-width': '60px'
            }
        },
        {
            selector: 'edge',
            style: {
                'curve-style': 'bezier',
                'width': 2,
                'target-arrow-shape': 'triangle',
                'font-size': '9px',
                'text-rotation': 'autorotate',
                'text-background-opacity': 0.8,
                'text-background-color': isDark ? '#090e1a' : '#ffffff',
                'text-background-padding': '2px',
                'color': labelColor,
                'font-family': 'JetBrains Mono, monospace'
            }
        }
    ];

    if (graphType === 'ast') {
        styles.push(
            {
                selector: 'node[type="Program"]',
                style: {
                    'background-color': '#4f46e5',
                    'color': '#ffffff',
                    'width': '70px',
                    'height': '40px',
                    'shape': 'round-rectangle'
                }
            },
            {
                selector: 'node[type="FunctionDecl"]',
                style: {
                    'background-color': '#06b6d4',
                    'color': '#ffffff',
                    'width': '80px',
                    'height': '40px',
                    'shape': 'round-rectangle'
                }
            },
            {
                selector: 'node[type="CompoundStmt"]',
                style: {
                    'background-color': '#64748b',
                    'color': '#ffffff',
                    'shape': 'ellipse'
                }
            },
            {
                selector: 'node[type="VarDecl"]',
                style: {
                    'background-color': '#10b981',
                    'color': '#ffffff',
                    'shape': 'round-rectangle'
                }
            },
            {
                selector: 'node[type="Assignment"]',
                style: {
                    'background-color': '#d97706',
                    'color': '#ffffff',
                    'shape': 'round-rectangle'
                }
            },
            {
                selector: 'node[type="Literal"], node[type="Variable"]',
                style: {
                    'background-color': isDark ? '#020617' : '#e2e8f0',
                    'border-color': '#4f46e5',
                    'border-width': '1.5px',
                    'shape': 'tag',
                    'width': '55px',
                    'height': '28px'
                }
            },
            {
                selector: 'edge',
                style: {
                    'line-color': isDark ? '#475569' : '#94a3b8',
                    'target-arrow-color': isDark ? '#475569' : '#94a3b8',
                }
            }
        );
    } else if (graphType === 'cfg') {
        styles.push(
            {
                selector: 'node[type="Start"], node[type="End"]',
                style: {
                    'background-color': '#10b981',
                    'color': '#ffffff',
                    'shape': 'ellipse',
                    'width': '60px',
                    'height': '40px'
                }
            },
            {
                selector: 'node[type="Statement"]',
                style: {
                    'background-color': '#3b82f6',
                    'color': '#ffffff',
                    'shape': 'round-rectangle',
                    'width': '95px',
                    'height': '40px',
                    'text-max-width': '90px'
                }
            },
            {
                selector: 'node[type="Condition"]',
                style: {
                    'background-color': '#f59e0b',
                    'color': '#000000',
                    'shape': 'diamond',
                    'width': '85px',
                    'height': '55px',
                    'text-max-width': '75px'
                }
            },
            {
                selector: 'edge',
                style: {
                    'line-color': '#10b981',
                    'target-arrow-color': '#10b981',
                    'label': 'data(label)',
                    'line-style': 'dashed'
                }
            },
            {
                selector: 'edge[label="False"]',
                style: {
                    'line-color': '#ef4444',
                    'target-arrow-color': '#ef4444',
                    'color': '#ef4444'
                }
            },
            {
                selector: 'edge[label="True"]',
                style: {
                    'color': '#10b981'
                }
            }
        );
    } else if (graphType === 'dfg') {
        styles.push(
            {
                selector: 'node',
                style: {
                    'background-color': '#8b5cf6',
                    'color': '#ffffff',
                    'shape': 'round-rectangle',
                    'width': '90px',
                    'height': '38px',
                    'text-max-width': '85px'
                }
            },
            {
                selector: 'edge',
                style: {
                    'line-color': '#8b5cf6',
                    'target-arrow-color': '#8b5cf6',
                    'label': 'data(label)',
                    'line-style': 'dotted'
                }
            }
        );
    } else if (graphType === 'cpg') {
        // Multi-relation Code Property Graph overlay stylings
        styles.push(
            {
                selector: 'node[type="Program"]',
                style: { 'background-color': '#4f46e5', 'color': '#ffffff', 'shape': 'round-rectangle' }
            },
            {
                selector: 'node[type="FunctionDecl"]',
                style: { 'background-color': '#06b6d4', 'color': '#ffffff', 'shape': 'round-rectangle' }
            },
            {
                selector: 'node[type="CompoundStmt"]',
                style: { 'background-color': '#64748b', 'color': '#ffffff', 'shape': 'ellipse' }
            },
            {
                selector: 'node[type="VarDecl"]',
                style: { 'background-color': '#10b981', 'color': '#ffffff', 'shape': 'round-rectangle' }
            },
            {
                selector: 'node[type="Assignment"]',
                style: { 'background-color': '#d97706', 'color': '#ffffff', 'shape': 'round-rectangle' }
            },
            {
                selector: 'node[type="Literal"], node[type="Variable"]',
                style: {
                    'background-color': isDark ? '#020617' : '#e2e8f0',
                    'border-color': '#4f46e5',
                    'shape': 'tag'
                }
            },
            // Edge Styles based on relation type
            {
                selector: 'edge[relation="AST"]',
                style: {
                    'line-color': isDark ? '#5c697a' : '#94a3b8',
                    'target-arrow-color': isDark ? '#5c697a' : '#94a3b8',
                    'line-style': 'solid',
                    'width': 1.5
                }
            },
            {
                selector: 'edge[relation="CFG"]',
                style: {
                    'line-color': '#10b981',
                    'target-arrow-color': '#10b981',
                    'line-style': 'dashed',
                    'label': 'data(label)',
                    'color': '#10b981',
                    'width': 2
                }
            },
            {
                selector: 'edge[relation="CFG"][label="False"]',
                style: {
                    'line-color': '#ef4444',
                    'target-arrow-color': '#ef4444',
                    'color': '#ef4444'
                }
            },
            {
                selector: 'edge[relation="DFG"]',
                style: {
                    'line-color': '#8b5cf6',
                    'target-arrow-color': '#8b5cf6',
                    'line-style': 'dotted',
                    'label': 'data(label)',
                    'color': '#8b5cf6',
                    'width': 2
                }
            }
        );
    }

    return styles;
}

// 1. AST Graph Constructor
function renderAstGraph(cyElements) {
    if (state.graphs.ast) {
        state.graphs.ast.destroy();
    }
    
    state.graphs.ast = cytoscape({
        container: document.getElementById('ast-canvas'),
        elements: cyElements,
        style: getCytoscapeStyle('ast'),
        layout: {
            name: 'dagre',
            nodeSep: 40,
            rankSep: 60,
            rankDir: 'TB'
        }
    });
}

// 2. CFG Graph Constructor
function renderCfgGraph(cyElements) {
    if (state.graphs.cfg) {
        state.graphs.cfg.destroy();
    }
    
    state.graphs.cfg = cytoscape({
        container: document.getElementById('cfg-canvas'),
        elements: cyElements,
        style: getCytoscapeStyle('cfg'),
        layout: {
            name: 'dagre',
            nodeSep: 50,
            rankSep: 60,
            rankDir: 'TB'
        }
    });
}

// 3. DFG Graph Constructor
function renderDfgGraph(cyElements) {
    if (state.graphs.dfg) {
        state.graphs.dfg.destroy();
    }
    
    state.graphs.dfg = cytoscape({
        container: document.getElementById('dfg-canvas'),
        elements: cyElements,
        style: getCytoscapeStyle('dfg'),
        layout: {
            name: 'cose',
            componentSpacing: 100,
            nodeRepulsion: (node) => 400000,
            nestingFactor: 5,
            gravity: 80,
            numIter: 1000,
            initialTemp: 200,
            coolingFactor: 0.95
        }
    });
}

// 4. CPG Graph Constructor
function renderCpgGraph(cyElements) {
    if (state.graphs.cpg) {
        state.graphs.cpg.destroy();
    }
    
    state.graphs.cpg = cytoscape({
        container: document.getElementById('cpg-canvas'),
        elements: cyElements,
        style: getCytoscapeStyle('cpg'),
        layout: {
            name: 'dagre',
            nodeSep: 60,
            rankSep: 70,
            rankDir: 'TB'
        }
    });

    // Make sure CPG layer checkbox toggles are fully reset and checked
    document.querySelectorAll('.cpg-layer-toggle').forEach(chk => {
        chk.checked = true;
    });
}

// Graph Canvas Navigation Helpers
function resetGraph(key) {
    if (state.graphs[key]) {
        state.graphs[key].reset();
        state.graphs[key].fit();
    }
}

function fitGraph(key) {
    if (state.graphs[key]) {
        state.graphs[key].fit();
    }
}

// CPG Edge Layer Filtering Control
function toggleCPGRelations(relationType, isVisible) {
    const cpg = state.graphs.cpg;
    if (!cpg) return;

    cpg.batch(() => {
        const edges = cpg.edges(`[relation="${relationType}"]`);
        if (isVisible) {
            edges.style('display', 'element');
        } else {
            edges.style('display', 'none');
        }
    });
}
