// PURPOSE: Server control - handles llama.cpp server start/stop operations with complete parameter collection, validation, status monitoring, and UI updates
// DEPENDENCIES: utils.js, model_selector.js (getModelConfiguration, validateModelConfiguration)
// VERSION: 1.0.0
// DATE/TIME: 2025-11-03 19:15:00
// DIRECTORY: frontend/static/js/
// NAME OF FILE: server_control.js
// ENVIRONMENT: Browser JavaScript

// ==========================================
// SERVER CONTROL
// ==========================================

/**
 * Start llama.cpp server with all parameters
 */
async function startServer() {
    try {
        // Validate model configuration first
        if (!validateModelConfiguration()) {
            return;
        }
        
        showLoading('Starting llama.cpp server...');
        addLogEntry('server-log', 'Preparing to start server...', 'info');
        
        // Collect all parameters
        const params = collectServerParameters();
        
        // Log parameters
        addLogEntry('server-log', `Model: ${params.model_path}`, 'info');
        if (params.mmproj_path) {
            addLogEntry('server-log', `MMProj: ${params.mmproj_path}`, 'info');
        }
        addLogEntry('server-log', `GPU Layers: ${params.gpu_layers}, Context: ${params.ctx_size}`, 'info');
        
        // Disable start button, enable stop button
        disableButton('start-server-btn');
        
        // Call API to start server
        const response = await apiPost('/api/server/start', params);
        
        addLogEntry('server-log', '✅ Server started successfully!', 'success');
        showSuccess('Server started successfully');
        
        // Update UI
        updateServerStatus('running');
        enableButton('stop-server-btn');
        
        // Enable conversion button
        enableButton('start-conversion-btn');
        
        // Start monitoring server status
        startServerStatusMonitoring();
        
    } catch (error) {
        console.error('Error starting server:', error);
        addLogEntry('server-log', `❌ Error: ${error.message}`, 'error');
        showError('Failed to start server: ' + error.message);
        
        // Re-enable start button
        enableButton('start-server-btn');
        updateServerStatus('stopped');
        
    } finally {
        hideLoading();
    }
}

/**
 * Stop llama.cpp server
 */
async function stopServer() {
    try {
        showLoading('Stopping llama.cpp server...');
        addLogEntry('server-log', 'Stopping server...', 'info');
        
        // Disable stop button
        disableButton('stop-server-btn');
        
        // Call API to stop server
        const response = await apiPost('/api/server/stop', {});
        
        addLogEntry('server-log', '✅ Server stopped successfully', 'success');
        showSuccess('Server stopped successfully');
        
        // Update UI
        updateServerStatus('stopped');
        enableButton('start-server-btn');
        
        // Disable conversion button
        disableButton('start-conversion-btn');
        
        // Stop monitoring
        stopServerStatusMonitoring();
        
    } catch (error) {
        console.error('Error stopping server:', error);
        addLogEntry('server-log', `❌ Error: ${error.message}`, 'error');
        showError('Failed to stop server: ' + error.message);
        
        // Re-enable stop button
        enableButton('stop-server-btn');
        
    } finally {
        hideLoading();
    }
}

// ==========================================
// PARAMETER COLLECTION
// ==========================================

/**
 * Collect all server parameters from UI
 * @returns {object} Complete server parameters
 */
function collectServerParameters() {
    // Get model configuration
    const modelConfig = getModelConfiguration();
    
    // Collect all parameters
    return {
        // Model paths
        llama_path: modelConfig.llama_path,
        model_path: modelConfig.model_path,
        mmproj_path: modelConfig.mmproj_path,
        
        // Core parameters
        gpu_layers: parseInt(document.getElementById('gpu-layers').value),
        ctx_size: parseInt(document.getElementById('ctx-size').value),
        threads: parseInt(document.getElementById('threads').value),
        batch_size: parseInt(document.getElementById('batch-size').value),
        cache_type: document.getElementById('cache-type').value,
        
        // Generation parameters
        temperature: parseFloat(document.getElementById('temperature').value),
        max_tokens: parseInt(document.getElementById('max-tokens').value),
        seed: parseInt(document.getElementById('seed').value),
        
        // Mirostat parameters
        mirostat_mode: parseInt(document.getElementById('mirostat-mode').value),
        mirostat_tau: parseFloat(document.getElementById('mirostat-tau').value),
        mirostat_eta: parseFloat(document.getElementById('mirostat-eta').value),
        
        // Feature flags
        flash_attention: document.getElementById('flash-attention').checked,
        mlock: document.getElementById('mlock').checked,
        do_sample: document.getElementById('do-sample').checked
    };
}

// ==========================================
// STATUS MONITORING
// ==========================================

let serverStatusInterval = null;

/**
 * Start monitoring server status
 */
function startServerStatusMonitoring() {
    // Check status every 5 seconds
    serverStatusInterval = setInterval(async () => {
        try {
            const status = await apiGet('/api/server/status');
            
            if (status.running) {
                updateServerStatus('running', status);
            } else {
                updateServerStatus('stopped');
                stopServerStatusMonitoring();
            }
            
        } catch (error) {
            console.error('Error checking server status:', error);
        }
    }, 5000);
}

/**
 * Stop monitoring server status
 */
function stopServerStatusMonitoring() {
    if (serverStatusInterval) {
        clearInterval(serverStatusInterval);
        serverStatusInterval = null;
    }
}

/**
 * Update server status display
 * @param {string} status - Status: 'running', 'stopped', 'error'
 * @param {object} statusData - Optional detailed status data
 */
function updateServerStatus(status, statusData = null) {
    const indicator = document.getElementById('server-status-indicator');
    const text = document.getElementById('server-status-text');
    
    if (status === 'running') {
        indicator.className = 'status-dot status-running';
        
        if (statusData) {
            const uptimeMin = Math.floor(statusData.uptime_seconds / 60);
            const uptimeSec = Math.floor(statusData.uptime_seconds % 60);
            text.textContent = `Server Running (${uptimeMin}m ${uptimeSec}s)`;
            
            // Update slots info if available
            if (statusData.slots_available !== null) {
                text.textContent += ` | Slots: ${statusData.slots_available}/${statusData.slots_total}`;
            }
        } else {
            text.textContent = 'Server Running';
        }
    } else if (status === 'stopped') {
        indicator.className = 'status-dot status-stopped';
        text.textContent = 'Server Stopped';
    } else if (status === 'error') {
        indicator.className = 'status-dot status-error';
        text.textContent = 'Server Error';
    }
}

// ==========================================
// INITIALIZATION
// ==========================================

// Check server status on page load
document.addEventListener('DOMContentLoaded', async function() {
    try {
        const status = await apiGet('/api/server/status');
        
        if (status.running) {
            updateServerStatus('running', status);
            enableButton('stop-server-btn');
            disableButton('start-server-btn');
            enableButton('start-conversion-btn');
            startServerStatusMonitoring();
            
            addLogEntry('server-log', 'Server is already running', 'info');
        } else {
            updateServerStatus('stopped');
            enableButton('start-server-btn');
            disableButton('stop-server-btn');
            disableButton('start-conversion-btn');
        }
        
    } catch (error) {
        console.error('Error checking initial server status:', error);
        updateServerStatus('stopped');
    }
    
    console.log('✓ server_control.js loaded');
});
