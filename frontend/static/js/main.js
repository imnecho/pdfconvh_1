// PURPOSE: Main initialization with auto-scan, monitoring on load, and server parameter saving
// DEPENDENCIES: utils.js, model_selector.js, server_control.js, monitoring.js, conversion.js
// VERSION: 2.0.0
// DATE/TIME: 2025-11-07 16:00:00
// DIRECTORY: frontend/static/js/
// NAME OF FILE: main.js
// ENVIRONMENT: Browser JavaScript

// sequenceDiagram
//     participant Browser
//     participant Main
//     participant Config
//     participant ModelSelector
//     participant Monitoring
//     Browser->>Main: DOMContentLoaded
//     Main->>Config: loadConfiguration()
//     Config-->>Main: config data
//     Main->>Main: applyConfigurationToUI()
//     Main->>ModelSelector: autoScanDirectories()
//     Main->>Monitoring: startMonitoring()
//     Monitoring->>Monitoring: updateMonitoringStats()
//     Main->>Main: checkInitialServerStatus()
//     Main-->>Browser: Application Ready

// flowchart TD
//     Start[Page Load] --> Init[initializeApp]
//     Init --> LoadConfig[Load Configuration]
//     LoadConfig --> ApplyUI[Apply Config to UI]
//     ApplyUI --> AutoScan[Auto-scan Directories]
//     AutoScan --> StartMon[Start Monitoring]
//     StartMon --> CheckServer[Check Server Status]
//     CheckServer --> Ready[App Ready]
//     Ready --> MonLoop[Monitoring Loop]
//     MonLoop --> UpdateStats[Update Stats]
//     UpdateStats --> Wait1s[Wait 1 second]
//     Wait1s --> MonLoop

// --- CHANGELOG (latest 10 changes) ---
// [25.11.07] Added monitoring start on page load
// [25.11.07] Fixed server parameter saving for ALL parameters
// [25.11.07] Added mlock and mirostat parameter handling
// [25.11.07] Fixed monitoring to work from initialization
// [25.11.07] Added proper error handling for monitoring
// [25.11.07] Fixed configuration application to UI
// [25.11.07] Added auto-scan with saved selection restore
// [25.11.07] Improved server status checking
// [25.11.07] Added comprehensive parameter saving
// [25.11.07] Fixed monitoring interval management

// ==========================================
// GLOBAL STATE
// ==========================================

const AppState = {
    initialized: false,
    serverRunning: false,
    conversionRunning: false,
    config: null,
    monitoringInterval: null
};

// ==========================================
// INITIALIZATION
// ==========================================

async function initializeApp() {
    try {
        console.log('='.repeat(60));
        console.log('PDF to Markdown Converter - Initializing');
        console.log('='.repeat(60));
        
        // Load configuration
        await loadConfiguration();
        
        // Apply configuration to UI (including ALL server parameters)
        applyConfigurationToUI();
        
        // Auto-scan if directories are configured
        await autoScanDirectories();
        
        // Start system monitoring immediately
        startSystemMonitoring();
        
        // Check server status
        await checkInitialServerStatus();
        
        // Mark as initialized
        AppState.initialized = true;
        
        console.log('='.repeat(60));
        console.log('Application initialized successfully');
        console.log('='.repeat(60));
        
        showInfo('Application ready');
        
    } catch (error) {
        console.error('Failed to initialize application:', error);
        showError('Failed to initialize application: ' + error.message);
    }
}

async function loadConfiguration() {
    try {
        console.log('Loading configuration...');
        
        const config = await apiGet('/api/config/get');
        AppState.config = config;
        
        console.log('Configuration loaded');
        return config;
        
    } catch (error) {
        console.error('Error loading configuration:', error);
        throw error;
    }
}

function applyConfigurationToUI() {
    if (!AppState.config) {
        console.warn('No configuration to apply');
        return;
    }
    
    const config = AppState.config;
    
    try {
        // Apply llama.cpp path
        if (config.models && config.models.llama_cpp_path) {
            const llamaPath = document.getElementById('llama-path');
            if (llamaPath) llamaPath.value = config.models.llama_cpp_path;
        }
        
        // Apply model directories
        if (config.models && config.models.model_directory) {
            const modelDir = document.getElementById('model-dir');
            if (modelDir) modelDir.value = config.models.model_directory;
        }
        
        if (config.models && config.models.mmproj_directory) {
            const mmprojDir = document.getElementById('mmproj-dir');
            if (mmprojDir) mmprojDir.value = config.models.mmproj_directory;
        }
        
        // Apply ALL server parameters
        if (config.llama_server) {
            const server = config.llama_server;
            
            // Context and GPU
            if (server.ctx_size !== undefined) {
                const ctxSize = document.getElementById('ctx-size');
                if (ctxSize) ctxSize.value = server.ctx_size;
            }
            if (server.n_gpu_layers !== undefined) {
                const gpuLayers = document.getElementById('n-gpu-layers');
                if (gpuLayers) gpuLayers.value = server.n_gpu_layers;
            }
            
            // Threading and batch
            if (server.threads !== undefined) {
                const threads = document.getElementById('threads');
                if (threads) threads.value = server.threads;
            }
            if (server.batch_size !== undefined) {
                const batchSize = document.getElementById('batch-size');
                if (batchSize) batchSize.value = server.batch_size;
            }
            
            // Temperature and generation
            if (server.temperature !== undefined) {
                const temp = document.getElementById('temperature');
                if (temp) temp.value = server.temperature;
            }
            if (server.max_new_tokens !== undefined) {
                const maxTokens = document.getElementById('max-tokens');
                if (maxTokens) maxTokens.value = server.max_new_tokens;
            }
            
            // Cache type
            if (server.cache_type !== undefined) {
                const cacheType = document.getElementById('cache-type');
                if (cacheType) cacheType.value = server.cache_type;
            }
            
            // Seed
            if (server.seed !== undefined) {
                const seed = document.getElementById('seed');
                if (seed) seed.value = server.seed;
            }
            
            // Mirostat parameters - FIXED
            if (server.mirostat_mode !== undefined) {
                const mirostatMode = document.getElementById('mirostat-mode');
                if (mirostatMode) mirostatMode.value = server.mirostat_mode;
            }
            if (server.mirostat_tau !== undefined) {
                const mirostatTau = document.getElementById('mirostat-tau');
                if (mirostatTau) mirostatTau.value = server.mirostat_tau;
            }
            if (server.mirostat_eta !== undefined) {
                const mirostatEta = document.getElementById('mirostat-eta');
                if (mirostatEta) mirostatEta.value = server.mirostat_eta;
            }
            
            // Optimization flags - FIXED
            if (server.flash_attention !== undefined) {
                const flashAttn = document.getElementById('flash-attention');
                if (flashAttn) flashAttn.checked = server.flash_attention;
            }
            if (server.mlock !== undefined) {
                const mlock = document.getElementById('mlock');
                if (mlock) mlock.checked = server.mlock;
            }
            if (server.do_sample !== undefined) {
                const doSample = document.getElementById('do-sample');
                if (doSample) doSample.checked = server.do_sample;
            }
        }
        
        // Apply output settings
        if (config.output && config.output.temp_directory) {
            const tempDir = document.getElementById('temp-dir');
            if (tempDir) tempDir.value = config.output.temp_directory;
        }
        
        // Apply conversion settings
        if (config.conversion && config.conversion.default_output_format) {
            const outputFormat = document.getElementById('output-format');
            if (outputFormat) outputFormat.value = config.conversion.default_output_format;
        }
        
        console.log('Configuration applied to UI');
        
    } catch (error) {
        console.error('Error applying configuration to UI:', error);
    }
}

// ==========================================
// SAVE SERVER PARAMETERS TO CONFIG
// ==========================================

async function saveServerParametersToConfig() {
    try {
        const updates = [];
        
        // Get all server parameter values
        const ctxSize = document.getElementById('ctx-size')?.value;
        if (ctxSize) updates.push({ key: 'llama_server.ctx_size', value: parseInt(ctxSize) });
        
        const gpuLayers = document.getElementById('n-gpu-layers')?.value;
        if (gpuLayers) updates.push({ key: 'llama_server.n_gpu_layers', value: parseInt(gpuLayers) });
        
        const threads = document.getElementById('threads')?.value;
        if (threads) updates.push({ key: 'llama_server.threads', value: parseInt(threads) });
        
        const batchSize = document.getElementById('batch-size')?.value;
        if (batchSize) updates.push({ key: 'llama_server.batch_size', value: parseInt(batchSize) });
        
        const temperature = document.getElementById('temperature')?.value;
        if (temperature) updates.push({ key: 'llama_server.temperature', value: parseFloat(temperature) });
        
        const maxTokens = document.getElementById('max-tokens')?.value;
        if (maxTokens) updates.push({ key: 'llama_server.max_new_tokens', value: parseInt(maxTokens) });
        
        const cacheType = document.getElementById('cache-type')?.value;
        if (cacheType) updates.push({ key: 'llama_server.cache_type', value: cacheType });
        
        const seed = document.getElementById('seed')?.value;
        if (seed) updates.push({ key: 'llama_server.seed', value: parseInt(seed) });
        
        // Mirostat parameters
        const mirostatMode = document.getElementById('mirostat-mode')?.value;
        if (mirostatMode !== undefined) updates.push({ key: 'llama_server.mirostat_mode', value: parseInt(mirostatMode) });
        
        const mirostatTau = document.getElementById('mirostat-tau')?.value;
        if (mirostatTau) updates.push({ key: 'llama_server.mirostat_tau', value: parseFloat(mirostatTau) });
        
        const mirostatEta = document.getElementById('mirostat-eta')?.value;
        if (mirostatEta) updates.push({ key: 'llama_server.mirostat_eta', value: parseFloat(mirostatEta) });
        
        // Optimization flags
        const flashAttn = document.getElementById('flash-attention')?.checked;
        if (flashAttn !== undefined) updates.push({ key: 'llama_server.flash_attention', value: flashAttn });
        
        const mlock = document.getElementById('mlock')?.checked;
        if (mlock !== undefined) updates.push({ key: 'llama_server.mlock', value: mlock });
        
        const doSample = document.getElementById('do-sample')?.checked;
        if (doSample !== undefined) updates.push({ key: 'llama_server.do_sample', value: doSample });
        
        // Save all updates
        for (const update of updates) {
            await apiPost('/api/config/update', update);
        }
        
        console.log('Server parameters saved to configuration');
        
    } catch (error) {
        console.error('Error saving server parameters:', error);
    }
}

// ==========================================
// AUTO-SCAN DIRECTORIES
// ==========================================

async function autoScanDirectories() {
    if (!AppState.config || !AppState.config.models) {
        return;
    }
    
    const modelDir = AppState.config.models.model_directory;
    const mmprojDir = AppState.config.models.mmproj_directory;
    const selectedModel = AppState.config.models.selected_model_path;
    const selectedMmproj = AppState.config.models.selected_mmproj_path;
    
    // Auto-scan model directory
    if (modelDir) {
        try {
            console.log('Auto-scanning model directory:', modelDir);
            
            const response = await apiPost('/api/models/scan', {
                directory: modelDir
            });
            
            if (response.models && response.models.length > 0) {
                const options = response.models.map(model => ({
                    value: model.path,
                    text: `${model.name} (${model.size_human}${model.quantization ? ', ' + model.quantization : ''})`
                }));
                
                populateDropdown('model-select', options, '-- Select a model --');
                console.log(`Auto-scanned ${response.models.length} models`);
                
                // Auto-select saved model
                if (selectedModel) {
                    const modelSelect = document.getElementById('model-select');
                    if (modelSelect) {
                        modelSelect.value = selectedModel;
                        onModelSelected(); // Trigger selection event
                        console.log('Auto-selected model:', selectedModel);
                    }
                }
            }
        } catch (error) {
            console.error('Error auto-scanning models:', error);
        }
    }
    
    // Auto-scan mmproj directory
    if (mmprojDir) {
        try {
            console.log('Auto-scanning mmproj directory:', mmprojDir);
            
            const response = await apiPost('/api/mmproj/scan', {
                directory: mmprojDir
            });
            
            if (response.mmprojs && response.mmprojs.length > 0) {
                const options = response.mmprojs.map(mmproj => ({
                    value: mmproj.path,
                    text: `${mmproj.name} (${mmproj.size_human})`
                }));
                
                populateDropdown('mmproj-select', options, '-- Select mmproj (optional) --');
                console.log(`Auto-scanned ${response.mmprojs.length} mmproj files`);
                
                // Auto-select saved mmproj
                if (selectedMmproj) {
                    const mmprojSelect = document.getElementById('mmproj-select');
                    if (mmprojSelect) {
                        mmprojSelect.value = selectedMmproj;
                        onMmprojSelected(); // Trigger selection event
                        console.log('Auto-selected mmproj:', selectedMmproj);
                    }
                }
            }
        } catch (error) {
            console.error('Error auto-scanning mmproj:', error);
        }
    }
}

// ==========================================
// SYSTEM MONITORING
// ==========================================

function startSystemMonitoring() {
    // Stop any existing monitoring
    if (AppState.monitoringInterval) {
        clearInterval(AppState.monitoringInterval);
    }
    
    console.log('Starting system monitoring...');
    
    // Initial update
    updateMonitoringStats();
    
    // Start interval (1 second updates)
    AppState.monitoringInterval = setInterval(() => {
        updateMonitoringStats();
    }, 1000);
    
    console.log('System monitoring started (1s interval)');
}

async function updateMonitoringStats() {
    try {
        const stats = await apiGet('/api/monitoring/stats');
        
        // Update VRAM display
        if (stats.vram_used !== undefined && stats.vram_total !== undefined) {
            updateVRAMDisplay(stats.vram_used, stats.vram_total);
        }
        
        // Update RAM display
        if (stats.ram_used !== undefined && stats.ram_total !== undefined) {
            updateRAMDisplay(stats.ram_used, stats.ram_total);
        }
        
        // Update GPU Temperature display
        if (stats.gpu_temp !== undefined) {
            updateGPUTempDisplay(stats.gpu_temp);
        }
        
        // Update Throttle Status display
        if (stats.throttle_status !== undefined) {
            updateThrottleDisplay(stats.throttle_status);
        }
        
    } catch (error) {
        // Don't spam console with errors - monitoring will continue
        console.debug('Monitoring update failed:', error.message);
    }
}

function updateVRAMDisplay(used, total) {
    const bar = document.getElementById('vram-bar');
    const text = document.getElementById('vram-text');
    
    if (!bar || !text) return;
    
    const percent = total > 0 ? (used / total) * 100 : 0;
    
    bar.style.width = percent + '%';
    bar.className = 'progress-bar progress-vram';
    
    if (percent > 90) {
        bar.classList.add('progress-critical');
    } else if (percent > 70) {
        bar.classList.add('progress-warning');
    }
    
    const usedMB = Math.round(used / (1024 * 1024));
    const totalMB = Math.round(total / (1024 * 1024));
    text.textContent = `${usedMB} MB / ${totalMB} MB (${percent.toFixed(1)}%)`;
}

function updateRAMDisplay(used, total) {
    const bar = document.getElementById('ram-bar');
    const text = document.getElementById('ram-text');
    
    if (!bar || !text) return;
    
    const percent = total > 0 ? (used / total) * 100 : 0;
    
    bar.style.width = percent + '%';
    bar.className = 'progress-bar progress-ram';
    
    if (percent > 90) {
        bar.classList.add('progress-critical');
    } else if (percent > 80) {
        bar.classList.add('progress-warning');
    }
    
    const usedGB = (used / (1024 * 1024 * 1024)).toFixed(1);
    const totalGB = (total / (1024 * 1024 * 1024)).toFixed(1);
    text.textContent = `${usedGB} GB / ${totalGB} GB (${percent.toFixed(1)}%)`;
}

function updateGPUTempDisplay(temp) {
    const text = document.getElementById('gpu-temp-text');
    const indicator = document.getElementById('gpu-temp-indicator');
    
    if (!text) return;
    
    text.textContent = `${temp}°C`;
    
    if (indicator) {
        indicator.className = 'status-indicator';
        if (temp >= 85) {
            indicator.classList.add('status-critical');
        } else if (temp >= 79) {
            indicator.classList.add('status-warning');
        } else {
            indicator.classList.add('status-ok');
        }
    }
}

function updateThrottleDisplay(status) {
    const text = document.getElementById('throttle-text');
    const indicator = document.getElementById('throttle-indicator');
    
    if (!text) return;
    
    text.textContent = status === 'active' ? 'ACTIVE' : 'Inactive';
    
    if (indicator) {
        indicator.className = 'status-indicator';
        if (status === 'active') {
            indicator.classList.add('status-warning');
        } else {
            indicator.classList.add('status-ok');
        }
    }
}

// ==========================================
// SERVER STATUS
// ==========================================

async function checkInitialServerStatus() {
    try {
        const status = await apiGet('/api/server/status');
        AppState.serverRunning = status.running;
        
        if (status.running) {
            console.log('Server is running');
            updateServerStatusUI(true, status.port, status.model);
        } else {
            console.log('Server is stopped');
            updateServerStatusUI(false);
        }
        
    } catch (error) {
        console.error('Error checking server status:', error);
        updateServerStatusUI(false);
    }
}

function updateServerStatusUI(running, port = null, model = null) {
    const statusText = document.getElementById('server-status-text');
    const statusIndicator = document.getElementById('server-status-indicator');
    
    if (statusText) {
        if (running) {
            statusText.textContent = `Running on port ${port}${model ? ' - ' + model : ''}`;
        } else {
            statusText.textContent = 'Stopped';
        }
    }
    
    if (statusIndicator) {
        statusIndicator.className = 'status-indicator';
        statusIndicator.classList.add(running ? 'status-ok' : 'status-stopped');
    }
    
    // Update button states
    const startBtn = document.getElementById('start-server-btn');
    const stopBtn = document.getElementById('stop-server-btn');
    
    if (startBtn) startBtn.disabled = running;
    if (stopBtn) stopBtn.disabled = !running;
}

// ==========================================
// EVENT LISTENERS
// ==========================================

// Add event listeners for server parameter changes to auto-save
document.addEventListener('DOMContentLoaded', function() {
    // Server parameter inputs that should auto-save on change
    const serverParams = [
        'ctx-size', 'n-gpu-layers', 'threads', 'batch-size',
        'temperature', 'max-tokens', 'cache-type', 'seed',
        'mirostat-mode', 'mirostat-tau', 'mirostat-eta',
        'flash-attention', 'mlock', 'do-sample'
    ];
    
    serverParams.forEach(id => {
        const element = document.getElementById(id);
        if (element) {
            // Use 'change' event for better UX (saves after user finishes changing)
            element.addEventListener('change', saveServerParametersToConfig);
        }
    });
});

// ==========================================
// KEYBOARD SHORTCUTS
// ==========================================

function handleKeyboardShortcuts(event) {
    // Ctrl/Cmd + S: Save configuration (on config page)
    if ((event.ctrlKey || event.metaKey) && event.key === 's') {
        if (window.location.pathname === '/config') {
            event.preventDefault();
            saveConfiguration();
        }
    }
    
    // Escape: Stop conversion
    if (event.key === 'Escape') {
        if (AppState.conversionRunning) {
            stopConversion();
        }
    }
}

// ==========================================
// ERROR HANDLERS
// ==========================================

function handleGlobalError(event) {
    console.error('Global error:', event.error);
    
    if (event.error && event.error.message) {
        const message = event.error.message;
        if (message.includes('Failed to fetch') || message.includes('NetworkError')) {
            showError('Network error - please check server connection');
        }
    }
}

function handleUnhandledRejection(event) {
    console.error('Unhandled promise rejection:', event.reason);
}

// ==========================================
// MAIN INITIALIZATION
// ==========================================

// Initialize when DOM is ready
document.addEventListener('DOMContentLoaded', function() {
    console.log('DOM Content Loaded - Starting initialization');
    
    // Initialize application
    initializeApp();
    
    // Setup event handlers
    document.addEventListener('keydown', handleKeyboardShortcuts);
    window.addEventListener('error', handleGlobalError);
    window.addEventListener('unhandledrejection', handleUnhandledRejection);
});

// Cleanup on page unload
window.addEventListener('beforeunload', function() {
    if (AppState.monitoringInterval) {
        clearInterval(AppState.monitoringInterval);
    }
});

console.log('✓ main.js loaded');

// classDiagram
//     class AppState {
//         +initialized: boolean
//         +serverRunning: boolean
//         +conversionRunning: boolean
//         +config: Object
//         +monitoringInterval: number
//     }
//     class Main {
//         +initializeApp()
//         +loadConfiguration()
//         +applyConfigurationToUI()
//         +saveServerParametersToConfig()
//         +autoScanDirectories()
//         +startSystemMonitoring()
//         +updateMonitoringStats()
//         +checkInitialServerStatus()
//         +updateServerStatusUI()
//     }
//     Main --> AppState : uses
//     Main --> Config : loads
//     Main --> ModelSelector : triggers
//     Main --> Monitoring : manages
