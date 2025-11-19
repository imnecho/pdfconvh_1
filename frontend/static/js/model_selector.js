// PURPOSE: Model and MMProj selector - handles directory scanning, dropdown population, file selection, metadata display, and configuration persistence
// DEPENDENCIES/VERSIONS: utils.js (apiGet, apiPost, showError, showSuccess, populateDropdown), JavaScript ES6+
// VERSION: 2.0.0
// DATE/TIME: 2025-11-07 14:30:00
// DIRECTORY: frontend/static/js/
// NAME OF FILE: model_selector.js
// ENVIRONMENT: Browser JavaScript

// sequenceDiagram
//     participant User
//     participant UI
//     participant ModelSelector
//     participant API
//     participant Config
//     User->>UI: Page Load
//     UI->>ModelSelector: initializeModelSelector()
//     ModelSelector->>API: Load config
//     API-->>ModelSelector: Config data
//     ModelSelector->>ModelSelector: Validate directories
//     ModelSelector->>API: Scan model directory
//     API-->>ModelSelector: Model list
//     ModelSelector->>UI: Populate model dropdown
//     ModelSelector->>API: Scan mmproj directory
//     API-->>ModelSelector: MMProj list
//     ModelSelector->>UI: Populate mmproj dropdown
//     ModelSelector->>UI: Select saved items
//     User->>UI: Select model
//     UI->>ModelSelector: onModelSelected()
//     ModelSelector->>API: Save selection
//     API->>Config: Update config.json

// flowchart TD
//     Start[Page Load] --> Init[Initialize Model Selector]
//     Init --> LoadConfig[Load Configuration]
//     LoadConfig --> ValidateDirs{Directories Valid?}
//     ValidateDirs -->|No| ShowError[Show Error]
//     ValidateDirs -->|Yes| ScanModels[Scan Model Directory]
//     ScanModels --> PopulateModels[Populate Model Dropdown]
//     PopulateModels --> CheckSavedModel{Saved Model Exists?}
//     CheckSavedModel -->|Yes| SelectModel[Auto-Select Model]
//     CheckSavedModel -->|No| ScanMMProj[Scan MMProj Directory]
//     SelectModel --> ScanMMProj
//     ScanMMProj --> PopulateMMProj[Populate MMProj Dropdown]
//     PopulateMMProj --> CheckSavedMMProj{Saved MMProj Exists?}
//     CheckSavedMMProj -->|Yes| SelectMMProj[Auto-Select MMProj]
//     CheckSavedMMProj -->|No| Ready[System Ready]
//     SelectMMProj --> Ready
//     ShowError --> Stop[Stop]

// --- CHANGELOG (latest 10 changes) ---
// [25.11.07] Complete rewrite with auto-scan on load, proper configuration persistence
// [25.11.07] Added validation of directories before scanning
// [25.11.07] Added proper error handling with detailed error messages
// [25.11.07] Fixed model/mmproj selection saving to config.json
// [25.11.07] Added initialization function called on DOMContentLoaded
// [25.11.07] Improved dropdown population with saved selection restoration
// [25.11.07] Added configuration update API calls for persistence
// [25.11.07] Fixed directory path validation on startup
// [25.11.07] Added comprehensive error reporting for debugging
// [25.11.07] Implemented proper state management for selections

// ==========================================
// INITIALIZATION AND AUTO-SCAN
// ==========================================

/**
 * Initialize model selector on page load
 * Validates directories, scans for files, and restores saved selections
 */
async function initializeModelSelector() {
    try {
        console.log('=== Initializing Model Selector ===');
        
        // Load current configuration
        const config = await loadCurrentConfiguration();
        if (!config) {
            showError('Failed to load configuration');
            return;
        }
        
        // Store configuration globally for reference
        window.currentConfig = config;
        
        // Set directory values in UI
        if (config.models) {
            if (config.models.llama_cpp_path) {
                document.getElementById('llama-path').value = config.models.llama_cpp_path;
            }
            if (config.models.model_directory) {
                document.getElementById('model-dir').value = config.models.model_directory;
            }
            if (config.models.mmproj_directory) {
                document.getElementById('mmproj-dir').value = config.models.mmproj_directory;
            }
        }
        
        // Validate and scan directories
        const modelDirValid = await validateAndScanModelDirectory(config);
        const mmprojDirValid = await validateAndScanMmprojDirectory(config);
        
        // Update server button state
        updateServerButtonState();
        
        console.log('=== Model Selector Initialization Complete ===');
        console.log(`Models loaded: ${modelDirValid}`);
        console.log(`MMProj loaded: ${mmprojDirValid}`);
        
    } catch (error) {
        console.error('ERROR: Failed to initialize model selector:', error);
        showError('Failed to initialize model selector: ' + error.message);
    }
}

/**
 * Load current configuration from server
 * @returns {object|null} Configuration object or null on error
 */
async function loadCurrentConfiguration() {
    try {
        console.log('Loading configuration from server...');
        const config = await apiGet('/api/config/get');
        console.log('Configuration loaded successfully');
        return config;
    } catch (error) {
        console.error('ERROR: Failed to load configuration:', error);
        return null;
    }
}

/**
 * Validate and scan model directory
 * @param {object} config - Configuration object
 * @returns {boolean} True if successful
 */
async function validateAndScanModelDirectory(config) {
    try {
        if (!config.models || !config.models.model_directory) {
            console.warn('No model directory configured');
            return false;
        }
        
        const modelDir = config.models.model_directory;
        console.log(`Validating model directory: ${modelDir}`);
        
        // Scan directory
        const response = await apiPost('/api/models/scan', {
            directory: modelDir
        });
        
        if (!response.models || response.models.length === 0) {
            console.warn('No GGUF models found in directory');
            populateDropdown('model-select', [], '-- No models found --');
            return false;
        }
        
        // Populate dropdown
        const options = response.models.map(model => ({
            value: model.path,
            text: `${model.name} (${model.size_human}${model.quantization ? ', ' + model.quantization : ''})`
        }));
        
        populateDropdown('model-select', options, '-- Select a model --');
        
        // Store models data
        window.modelsData = response.models;
        
        console.log(`Found ${response.models.length} GGUF model(s)`);
        
        // Auto-select saved model if exists
        if (config.models.selected_model_path) {
            const modelExists = response.models.some(m => m.path === config.models.selected_model_path);
            if (modelExists) {
                document.getElementById('model-select').value = config.models.selected_model_path;
                onModelSelected(false); // false = don't save again
                console.log(`Auto-selected model: ${config.models.selected_model_path}`);
            } else {
                console.warn(`Saved model not found: ${config.models.selected_model_path}`);
            }
        }
        
        return true;
        
    } catch (error) {
        console.error('ERROR: Failed to scan model directory:', error);
        showError('Failed to scan model directory: ' + error.message);
        populateDropdown('model-select', [], '-- Error scanning --');
        return false;
    }
}

/**
 * Validate and scan mmproj directory
 * @param {object} config - Configuration object
 * @returns {boolean} True if successful
 */
async function validateAndScanMmprojDirectory(config) {
    try {
        if (!config.models || !config.models.mmproj_directory) {
            console.warn('No mmproj directory configured');
            return false;
        }
        
        const mmprojDir = config.models.mmproj_directory;
        console.log(`Validating mmproj directory: ${mmprojDir}`);
        
        // Scan directory
        const response = await apiPost('/api/mmproj/scan', {
            directory: mmprojDir
        });
        
        if (!response.mmprojs || response.mmprojs.length === 0) {
            console.info('No mmproj files found (optional for text-only PDFs)');
            populateDropdown('mmproj-select', [], '-- No mmproj found (optional) --');
            return true; // Not an error - mmproj is optional
        }
        
        // Populate dropdown
        const options = response.mmprojs.map(mmproj => ({
            value: mmproj.path,
            text: `${mmproj.name} (${mmproj.size_human})`
        }));
        
        populateDropdown('mmproj-select', options, '-- Select mmproj (optional) --');
        
        // Store mmproj data
        window.mmprojsData = response.mmprojs;
        
        console.log(`Found ${response.mmprojs.length} mmproj file(s)`);
        
        // Auto-select saved mmproj if exists
        if (config.models.selected_mmproj_path) {
            const mmprojExists = response.mmprojs.some(m => m.path === config.models.selected_mmproj_path);
            if (mmprojExists) {
                document.getElementById('mmproj-select').value = config.models.selected_mmproj_path;
                onMmprojSelected(false); // false = don't save again
                console.log(`Auto-selected mmproj: ${config.models.selected_mmproj_path}`);
            } else {
                console.warn(`Saved mmproj not found: ${config.models.selected_mmproj_path}`);
            }
        }
        
        return true;
        
    } catch (error) {
        console.error('ERROR: Failed to scan mmproj directory:', error);
        showError('Failed to scan mmproj directory: ' + error.message);
        populateDropdown('mmproj-select', [], '-- Error scanning --');
        return false;
    }
}

// ==========================================
// LLAMA.CPP PATH MANAGEMENT
// ==========================================

/**
 * Browse for llama.cpp executable path
 * Note: Browser cannot actually browse files - prompts user to enter path
 */
function browseLlamaCppPath() {
    browseFilePath('llama-path', 'llama.cpp Executable Path');
}

/**
 * Test if llama.cpp path is valid and save to configuration
 */
async function testLlamaCppPath() {
    const llamaPath = document.getElementById('llama-path').value;
    const statusEl = document.getElementById('llama-path-status');
    
    if (!llamaPath || llamaPath.trim() === '') {
        statusEl.textContent = '⚠️ Please enter a path';
        statusEl.className = 'status-text status-warning';
        return;
    }
    
    try {
        // Save path to configuration
        await apiPost('/api/config/update', {
            key: 'models.llama_cpp_path',
            value: llamaPath
        });
        
        statusEl.textContent = '✓ Path saved (validation on server start)';
        statusEl.className = 'status-text status-success';
        
        console.log('Llama.cpp path saved:', llamaPath);
        
    } catch (error) {
        console.error('ERROR: Failed to save llama.cpp path:', error);
        statusEl.textContent = '✗ Failed to save path';
        statusEl.className = 'status-text status-error';
    }
}

// ==========================================
// MODEL DIRECTORY MANAGEMENT
// ==========================================

/**
 * Browse for model directory
 */
function browseModelDirectory() {
    browseFilePath('model-dir', 'Model Directory');
}

/**
 * Scan model directory for GGUF files and save directory to config
 */
async function scanModelDirectory() {
    const modelDir = document.getElementById('model-dir').value;
    
    if (!modelDir || modelDir.trim() === '') {
        showError('Please enter a model directory path');
        return;
    }
    
    try {
        showLoading('Scanning for GGUF models...');
        
        // Save directory to configuration first
        await apiPost('/api/config/update', {
            key: 'models.model_directory',
            value: modelDir
        });
        
        console.log('Model directory saved:', modelDir);
        
        // Scan directory
        const response = await apiPost('/api/models/scan', {
            directory: modelDir
        });
        
        const models = response.models;
        
        if (models.length === 0) {
            showWarning('No GGUF models found in directory');
            populateDropdown('model-select', [], '-- No models found --');
            return;
        }
        
        // Populate dropdown with models
        const options = models.map(model => ({
            value: model.path,
            text: `${model.name} (${model.size_human}${model.quantization ? ', ' + model.quantization : ''})`
        }));
        
        populateDropdown('model-select', options, '-- Select a model --');
        
        showSuccess(`Found ${models.length} GGUF model(s)`);
        
        // Store models data for later use
        window.modelsData = models;
        
    } catch (error) {
        console.error('ERROR: Failed to scan model directory:', error);
        showError('Failed to scan model directory: ' + error.message);
        populateDropdown('model-select', [], '-- Error scanning --');
    } finally {
        hideLoading();
    }
}

/**
 * Handle model selection change and save to configuration
 * @param {boolean} saveSelection - Whether to save selection to config (default: true)
 */
async function onModelSelected(saveSelection = true) {
    const modelPath = getDropdownValue('model-select');
    const infoEl = document.getElementById('model-info');
    
    if (!modelPath) {
        infoEl.textContent = '';
        
        // Clear saved selection
        if (saveSelection) {
            try {
                await apiPost('/api/config/update', {
                    key: 'models.selected_model_path',
                    value: ''
                });
                console.log('Model selection cleared');
            } catch (error) {
                console.error('ERROR: Failed to clear model selection:', error);
            }
        }
        
        updateServerButtonState();
        return;
    }
    
    // Find model data and update info display
    if (window.modelsData) {
        const model = window.modelsData.find(m => m.path === modelPath);
        if (model) {
            infoEl.textContent = `Size: ${model.size_human}${model.quantization ? ' | ' + model.quantization : ''}`;
            infoEl.className = 'info-text info-success';
        }
    }
    
    // Save selection to configuration
    if (saveSelection) {
        try {
            await apiPost('/api/config/update', {
                key: 'models.selected_model_path',
                value: modelPath
            });
            console.log('Model selection saved:', modelPath);
        } catch (error) {
            console.error('ERROR: Failed to save model selection:', error);
            showError('Failed to save model selection');
        }
    }
    
    // Enable start server button if model is selected
    updateServerButtonState();
}

// ==========================================
// MMPROJ DIRECTORY MANAGEMENT
// ==========================================

/**
 * Browse for mmproj directory
 */
function browseMmprojDirectory() {
    browseFilePath('mmproj-dir', 'MMProj Directory');
}

/**
 * Scan mmproj directory for mmproj files and save directory to config
 */
async function scanMmprojDirectory() {
    const mmprojDir = document.getElementById('mmproj-dir').value;
    
    if (!mmprojDir || mmprojDir.trim() === '') {
        showError('Please enter a mmproj directory path');
        return;
    }
    
    try {
        showLoading('Scanning for mmproj files...');
        
        // Save directory to configuration first
        await apiPost('/api/config/update', {
            key: 'models.mmproj_directory',
            value: mmprojDir
        });
        
        console.log('MMProj directory saved:', mmprojDir);
        
        // Scan directory
        const response = await apiPost('/api/mmproj/scan', {
            directory: mmprojDir
        });
        
        const mmprojs = response.mmprojs;
        
        if (mmprojs.length === 0) {
            showInfo('No mmproj files found (optional for text-only PDFs)');
            populateDropdown('mmproj-select', [], '-- No mmproj found (optional) --');
            return;
        }
        
        // Populate dropdown with mmproj files
        const options = mmprojs.map(mmproj => ({
            value: mmproj.path,
            text: `${mmproj.name} (${mmproj.size_human})`
        }));
        
        populateDropdown('mmproj-select', options, '-- Select mmproj (optional) --');
        
        showSuccess(`Found ${mmprojs.length} mmproj file(s)`);
        
        // Store mmproj data for later use
        window.mmprojsData = mmprojs;
        
    } catch (error) {
        console.error('ERROR: Failed to scan mmproj directory:', error);
        showError('Failed to scan mmproj directory: ' + error.message);
        populateDropdown('mmproj-select', [], '-- Error scanning --');
    } finally {
        hideLoading();
    }
}

/**
 * Handle mmproj selection change and save to configuration
 * @param {boolean} saveSelection - Whether to save selection to config (default: true)
 */
async function onMmprojSelected(saveSelection = true) {
    const mmprojPath = getDropdownValue('mmproj-select');
    const infoEl = document.getElementById('mmproj-info');
    
    if (!mmprojPath) {
        infoEl.textContent = 'No vision projector (text-only mode)';
        infoEl.className = 'info-text info-warning';
        
        // Clear saved selection
        if (saveSelection) {
            try {
                await apiPost('/api/config/update', {
                    key: 'models.selected_mmproj_path',
                    value: ''
                });
                console.log('MMProj selection cleared');
            } catch (error) {
                console.error('ERROR: Failed to clear mmproj selection:', error);
            }
        }
        return;
    }
    
    // Find mmproj data and update info display
    if (window.mmprojsData) {
        const mmproj = window.mmprojsData.find(m => m.path === mmprojPath);
        if (mmproj) {
            infoEl.textContent = `Size: ${mmproj.size_human}`;
            infoEl.className = 'info-text info-success';
        }
    }
    
    // Save selection to configuration
    if (saveSelection) {
        try {
            await apiPost('/api/config/update', {
                key: 'models.selected_mmproj_path',
                value: mmprojPath
            });
            console.log('MMProj selection saved:', mmprojPath);
        } catch (error) {
            console.error('ERROR: Failed to save mmproj selection:', error);
            showError('Failed to save mmproj selection');
        }
    }
}

// ==========================================
// HELPER FUNCTIONS
// ==========================================

/**
 * Update server button state based on configuration
 * Enable start button only if minimum requirements are met
 */
function updateServerButtonState() {
    const startBtn = document.getElementById('start-server-btn');
    const llamaPath = document.getElementById('llama-path').value;
    const modelPath = getDropdownValue('model-select');
    
    // Enable button if llama.cpp path and model are selected
    if (llamaPath && modelPath) {
        enableButton('start-server-btn');
        console.log('Server start button enabled');
    } else {
        disableButton('start-server-btn');
        console.log('Server start button disabled (missing requirements)');
    }
}

/**
 * Get all model/mmproj configuration for server start
 * @returns {object} Configuration object
 */
function getModelConfiguration() {
    return {
        llama_path: document.getElementById('llama-path').value,
        model_path: getDropdownValue('model-select'),
        mmproj_path: getDropdownValue('mmproj-select') || null
    };
}

/**
 * Validate model configuration
 * @returns {boolean} True if valid
 */
function validateModelConfiguration() {
    const config = getModelConfiguration();
    
    if (!config.llama_path || config.llama_path.trim() === '') {
        showError('Please enter llama.cpp executable path');
        return false;
    }
    
    if (!config.model_path) {
        showError('Please select a GGUF model');
        return false;
    }
    
    return true;
}

// ==========================================
// EVENT HANDLERS FOR INPUT CHANGES
// ==========================================

/**
 * Handle llama.cpp path input change
 */
async function onLlamaPathChange() {
    const llamaPath = document.getElementById('llama-path').value;
    if (llamaPath && llamaPath.trim() !== '') {
        try {
            await apiPost('/api/config/update', {
                key: 'models.llama_cpp_path',
                value: llamaPath
            });
            console.log('Llama.cpp path auto-saved:', llamaPath);
        } catch (error) {
            console.error('ERROR: Failed to save llama.cpp path:', error);
        }
    }
    updateServerButtonState();
}

/**
 * Handle model directory input change
 */
async function onModelDirChange() {
    const modelDir = document.getElementById('model-dir').value;
    if (modelDir && modelDir.trim() !== '') {
        try {
            await apiPost('/api/config/update', {
                key: 'models.model_directory',
                value: modelDir
            });
            console.log('Model directory auto-saved:', modelDir);
        } catch (error) {
            console.error('ERROR: Failed to save model directory:', error);
        }
    }
}

/**
 * Handle mmproj directory input change
 */
async function onMmprojDirChange() {
    const mmprojDir = document.getElementById('mmproj-dir').value;
    if (mmprojDir && mmprojDir.trim() !== '') {
        try {
            await apiPost('/api/config/update', {
                key: 'models.mmproj_directory',
                value: mmprojDir
            });
            console.log('MMProj directory auto-saved:', mmprojDir);
        } catch (error) {
            console.error('ERROR: Failed to save mmproj directory:', error);
        }
    }
}

// ==========================================
// INITIALIZATION
// ==========================================

// Initialize on page load
document.addEventListener('DOMContentLoaded', function() {
    console.log('model_selector.js - DOMContentLoaded event fired');
    
    // Initialize model selector with auto-scan
    initializeModelSelector();
    
    // Attach event listeners for auto-save
    const llamaPathInput = document.getElementById('llama-path');
    if (llamaPathInput) {
        llamaPathInput.addEventListener('blur', onLlamaPathChange);
        llamaPathInput.addEventListener('input', updateServerButtonState);
    }
    
    const modelDirInput = document.getElementById('model-dir');
    if (modelDirInput) {
        modelDirInput.addEventListener('blur', onModelDirChange);
    }
    
    const mmprojDirInput = document.getElementById('mmproj-dir');
    if (mmprojDirInput) {
        mmprojDirInput.addEventListener('blur', onMmprojDirChange);
    }
    
    console.log('✓ model_selector.js loaded and initialized');
});

// classDiagram
//     class ModelSelector {
//         +initializeModelSelector()
//         +loadCurrentConfiguration()
//         +validateAndScanModelDirectory(config)
//         +validateAndScanMmprojDirectory(config)
//         +browseLlamaCppPath()
//         +testLlamaCppPath()
//         +browseModelDirectory()
//         +scanModelDirectory()
//         +onModelSelected(saveSelection)
//         +browseMmprojDirectory()
//         +scanMmprojDirectory()
//         +onMmprojSelected(saveSelection)
//         +updateServerButtonState()
//         +getModelConfiguration()
//         +validateModelConfiguration()
//         +onLlamaPathChange()
//         +onModelDirChange()
//         +onMmprojDirChange()
//         -modelsData: Array
//         -mmprojsData: Array
//         -currentConfig: Object
//     }
//     class ConfigAPI {
//         +get(): Config
//         +update(key, value)
//         +save(config)
//     }
//     class ModelScanAPI {
//         +scanModels(directory): Models[]
//         +scanMmproj(directory): Mmprojs[]
//     }
//     ModelSelector --> ConfigAPI : uses
//     ModelSelector --> ModelScanAPI : uses
