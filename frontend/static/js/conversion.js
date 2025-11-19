// PURPOSE: Conversion control - handles PDF conversion operations including input/output directory selection, conversion start/stop, progress tracking, log updates, and template management
// DEPENDENCIES: utils.js (apiPost, showError, showSuccess, addLogEntry, etc.)
// VERSION: 1.0.0
// DATE/TIME: 2025-11-03 19:45:00
// DIRECTORY: frontend/static/js/
// NAME OF FILE: conversion.js
// ENVIRONMENT: Browser JavaScript

// ==========================================
// DIRECTORY SELECTION
// ==========================================

/**
 * Browse for input directory (PDFs)
 */
function browseInputDirectory() {
    browseFilePath('input-dir', 'Input Directory (PDFs)');
}

/**
 * Browse for output directory
 */
function browseOutputDirectory() {
    browseFilePath('output-dir', 'Output Directory');
}

/**
 * Browse for temporary directory
 */
function browseTempDirectory() {
    browseFilePath('temp-dir', 'Temporary Directory');
}

// ==========================================
// CONVERSION CONTROL
// ==========================================

/**
 * Start PDF conversion
 */
async function startConversion() {
    try {
        // Validate conversion configuration
        if (!validateConversionConfiguration()) {
            return;
        }
        
        showLoading('Starting conversion...');
        addLogEntry('conversion-log', 'Preparing to start conversion...', 'info');
        
        // Collect conversion parameters
        const params = collectConversionParameters();
        
        // Log parameters
        addLogEntry('conversion-log', `Input: ${params.input_dir}`, 'info');
        addLogEntry('conversion-log', `Output: ${params.output_dir}`, 'info');
        addLogEntry('conversion-log', `Format: ${params.output_format}`, 'info');
        
        // Update UI state
        disableButton('start-conversion-btn');
        enableButton('stop-conversion-btn');
        resetProgressBar('conversion-progress-bar');
        
        // Call API to start conversion
        const response = await apiPost('/api/conversion/start', params);
        
        addLogEntry('conversion-log', '✅ Conversion started successfully!', 'success');
        showSuccess('Conversion started');
        
        // Start polling for progress
        startConversionProgressPolling();
        
    } catch (error) {
        console.error('Error starting conversion:', error);
        addLogEntry('conversion-log', `❌ Error: ${error.message}`, 'error');
        showError('Failed to start conversion: ' + error.message);
        
        // Reset UI state
        enableButton('start-conversion-btn');
        disableButton('stop-conversion-btn');
        
    } finally {
        hideLoading();
    }
}

/**
 * Stop ongoing conversion
 */
async function stopConversion() {
    try {
        showLoading('Stopping conversion...');
        addLogEntry('conversion-log', 'Stopping conversion...', 'warning');
        
        // Disable stop button
        disableButton('stop-conversion-btn');
        
        // Call API to stop conversion
        const response = await apiPost('/api/conversion/stop', {});
        
        addLogEntry('conversion-log', '⏹️ Conversion stopped by user', 'warning');
        showWarning('Conversion stopped');
        
        // Stop polling
        stopConversionProgressPolling();
        
        // Reset UI state
        enableButton('start-conversion-btn');
        
    } catch (error) {
        console.error('Error stopping conversion:', error);
        addLogEntry('conversion-log', `❌ Error: ${error.message}`, 'error');
        showError('Failed to stop conversion: ' + error.message);
        
        // Re-enable stop button
        enableButton('stop-conversion-btn');
        
    } finally {
        hideLoading();
    }
}

// ==========================================
// PARAMETER COLLECTION
// ==========================================

/**
 * Collect all conversion parameters from UI
 * @returns {object} Conversion parameters
 */
function collectConversionParameters() {
    return {
        input_dir: document.getElementById('input-dir').value,
        output_dir: document.getElementById('output-dir').value,
        temp_dir: document.getElementById('temp-dir').value,
        output_format: document.getElementById('output-format').value,
        instructions: document.getElementById('instructions').value,
        temperature: parseFloat(document.getElementById('temperature').value),
        max_tokens: parseInt(document.getElementById('max-tokens').value)
    };
}

/**
 * Validate conversion configuration
 * @returns {boolean} True if valid
 */
function validateConversionConfiguration() {
    const inputDir = document.getElementById('input-dir').value;
    const outputDir = document.getElementById('output-dir').value;
    
    if (!inputDir || inputDir.trim() === '') {
        showError('Please enter an input directory');
        return false;
    }
    
    if (!outputDir || outputDir.trim() === '') {
        showError('Please enter an output directory');
        return false;
    }
    
    return true;
}

// ==========================================
// PROGRESS POLLING
// ==========================================

let progressPollingInterval = null;
let conversionStartTime = null;

/**
 * Start polling for conversion progress
 */
function startConversionProgressPolling() {
    conversionStartTime = Date.now();
    
    // Poll every 2 seconds
    progressPollingInterval = setInterval(async () => {
        await updateConversionProgress();
    }, 2000);
    
    // Also start elapsed time counter
    startElapsedTimeCounter();
}

/**
 * Stop polling for conversion progress
 */
function stopConversionProgressPolling() {
    if (progressPollingInterval) {
        clearInterval(progressPollingInterval);
        progressPollingInterval = null;
    }
    
    stopElapsedTimeCounter();
}

/**
 * Update conversion progress from API
 */
async function updateConversionProgress() {
    try {
        const status = await apiGet('/api/conversion/status');
        
        // Update progress bar
        if (status.progress !== undefined) {
            updateProgressBar('conversion-progress-bar', status.progress, status.progress.toFixed(1) + '%');
        }
        
        // Update current file
        if (status.current_file) {
            document.getElementById('current-file').textContent = status.current_file;
        }
        
        // Update time remaining
        if (status.time_remaining !== undefined) {
            document.getElementById('time-remaining').textContent = formatTime(status.time_remaining);
        }
        
        // Check if conversion completed
        if (status.status === 'completed') {
            handleConversionComplete(status);
        } else if (status.status === 'error') {
            handleConversionError(status);
        }
        
    } catch (error) {
        console.debug('Progress update failed:', error.message);
    }
}

/**
 * Handle conversion completion
 * @param {object} status - Final status
 */
function handleConversionComplete(status) {
    stopConversionProgressPolling();
    
    addLogEntry('conversion-log', '✅ Conversion completed successfully!', 'success');
    showSuccess('Conversion completed!');
    
    // Update progress to 100%
    updateProgressBar('conversion-progress-bar', 100, '100%');
    
    // Reset buttons
    enableButton('start-conversion-btn');
    disableButton('stop-conversion-btn');
    
    // Update statistics
    if (status.statistics) {
        updateStatistics(status.statistics);
    }
}

/**
 * Handle conversion error
 * @param {object} status - Error status
 */
function handleConversionError(status) {
    stopConversionProgressPolling();
    
    const errorMsg = status.error_message || 'Unknown error';
    addLogEntry('conversion-log', `❌ Conversion failed: ${errorMsg}`, 'error');
    showError('Conversion failed: ' + errorMsg);
    
    // Reset buttons
    enableButton('start-conversion-btn');
    disableButton('stop-conversion-btn');
}

// ==========================================
// TIME TRACKING
// ==========================================

let elapsedTimeInterval = null;

/**
 * Start elapsed time counter
 */
function startElapsedTimeCounter() {
    elapsedTimeInterval = setInterval(() => {
        if (conversionStartTime) {
            const elapsed = Math.floor((Date.now() - conversionStartTime) / 1000);
            document.getElementById('time-elapsed').textContent = formatTime(elapsed);
        }
    }, 1000);
}

/**
 * Stop elapsed time counter
 */
function stopElapsedTimeCounter() {
    if (elapsedTimeInterval) {
        clearInterval(elapsedTimeInterval);
        elapsedTimeInterval = null;
    }
}

// ==========================================
// TEMPLATE MANAGEMENT
// ==========================================

/**
 * Load a saved instruction template
 */
function loadTemplate() {
    const templateName = getDropdownValue('template-select');
    
    if (!templateName) {
        return;
    }
    
    // TODO: Implement actual template loading from server
    // For now, this is a placeholder
    showInfo('Template loading not yet implemented');
}

/**
 * Save current instructions as a template
 */
async function saveTemplate() {
    const instructions = document.getElementById('instructions').value;
    
    if (!instructions || instructions.trim() === '') {
        showError('Please enter some instructions first');
        return;
    }
    
    const templateName = prompt('Enter a name for this template:');
    
    if (!templateName || templateName.trim() === '') {
        return;
    }
    
    try {
        showLoading('Saving template...');
        
        await apiPost('/api/templates/save', {
            name: templateName,
            instructions: instructions
        });
        
        showSuccess(`Template "${templateName}" saved`);
        
        // Reload templates list
        await loadTemplatesList();
        
    } catch (error) {
        console.error('Error saving template:', error);
        showError('Failed to save template: ' + error.message);
    } finally {
        hideLoading();
    }
}

/**
 * Load templates list from server
 */
async function loadTemplatesList() {
    try {
        const response = await apiGet('/api/templates/list');
        const templates = response.templates;
        
        // Populate dropdown
        const options = Object.keys(templates).map(name => ({
            value: name,
            text: name
        }));
        
        populateDropdown('template-select', options, '-- Custom Instructions --');
        
    } catch (error) {
        console.error('Error loading templates:', error);
    }
}

// ==========================================
// INITIALIZATION
// ==========================================

document.addEventListener('DOMContentLoaded', function() {
    // Reset progress display
    resetProgressBar('conversion-progress-bar');
    document.getElementById('current-file').textContent = 'No file processing';
    document.getElementById('time-elapsed').textContent = '00:00:00';
    document.getElementById('time-remaining').textContent = '--:--:--';
    
    // Load templates list
    loadTemplatesList();
    
    console.log('✓ conversion.js loaded');
});

// Cleanup on page unload
window.addEventListener('beforeunload', function() {
    stopConversionProgressPolling();
});
