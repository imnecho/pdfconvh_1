// PURPOSE: Common utility functions for API calls, UI updates, loading overlay, notifications, and helper functions used across all JavaScript modules
// DEPENDENCIES: None (vanilla JavaScript)
// VERSION: 1.0.0
// DATE/TIME: 2025-11-03 18:30:00
// DIRECTORY: frontend/static/js/
// NAME OF FILE: utils.js
// ENVIRONMENT: Browser JavaScript

// ==========================================
// API CALL HELPERS
// ==========================================

/**
 * Make a GET request to the API
 * @param {string} endpoint - API endpoint (e.g., '/api/server/status')
 * @returns {Promise<any>} Response data
 */
async function apiGet(endpoint) {
    try {
        const response = await fetch(endpoint, {
            method: 'GET',
            headers: {
                'Content-Type': 'application/json'
            }
        });
        
        if (!response.ok) {
            const error = await response.json();
            throw new Error(error.error || `HTTP ${response.status}`);
        }
        
        return await response.json();
    } catch (error) {
        console.error(`API GET ${endpoint} failed:`, error);
        throw error;
    }
}

/**
 * Make a POST request to the API
 * @param {string} endpoint - API endpoint
 * @param {object} data - Request payload
 * @returns {Promise<any>} Response data
 */
async function apiPost(endpoint, data) {
    try {
        const response = await fetch(endpoint, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify(data)
        });
        
        if (!response.ok) {
            const error = await response.json();
            throw new Error(error.error || `HTTP ${response.status}`);
        }
        
        return await response.json();
    } catch (error) {
        console.error(`API POST ${endpoint} failed:`, error);
        throw error;
    }
}

// ==========================================
// LOADING OVERLAY
// ==========================================

/**
 * Show loading overlay with message
 * @param {string} message - Loading message to display
 */
function showLoading(message = 'Loading...') {
    const overlay = document.getElementById('loading-overlay');
    const messageEl = document.getElementById('loading-message');
    
    if (overlay) {
        if (messageEl) {
            messageEl.textContent = message;
        }
        overlay.style.display = 'flex';
    }
}

/**
 * Hide loading overlay
 */
function hideLoading() {
    const overlay = document.getElementById('loading-overlay');
    if (overlay) {
        overlay.style.display = 'none';
    }
}

// ==========================================
// NOTIFICATIONS / FLASH MESSAGES
// ==========================================

/**
 * Show a notification message
 * @param {string} message - Message to display
 * @param {string} type - Message type: 'success', 'error', 'warning', 'info'
 * @param {number} duration - Duration in ms (0 = persistent)
 */
function showNotification(message, type = 'info', duration = 5000) {
    const container = document.getElementById('flash-messages');
    if (!container) return;
    
    const notification = document.createElement('div');
    notification.className = `flash-message flash-${type}`;
    notification.textContent = message;
    
    // Add close button
    const closeBtn = document.createElement('span');
    closeBtn.className = 'flash-close';
    closeBtn.textContent = '×';
    closeBtn.onclick = () => notification.remove();
    notification.appendChild(closeBtn);
    
    container.appendChild(notification);
    
    // Auto-remove after duration
    if (duration > 0) {
        setTimeout(() => {
            notification.remove();
        }, duration);
    }
}

/**
 * Show success notification
 * @param {string} message - Success message
 */
function showSuccess(message) {
    showNotification(message, 'success');
}

/**
 * Show error notification
 * @param {string} message - Error message
 */
function showError(message) {
    showNotification(message, 'error', 10000);
}

/**
 * Show warning notification
 * @param {string} message - Warning message
 */
function showWarning(message) {
    showNotification(message, 'warning');
}

/**
 * Show info notification
 * @param {string} message - Info message
 */
function showInfo(message) {
    showNotification(message, 'info');
}

// ==========================================
// LOG BOX HELPERS
// ==========================================

/**
 * Add entry to a log box
 * @param {string} logBoxId - ID of log box element
 * @param {string} message - Log message
 * @param {string} type - Log type: 'info', 'success', 'error', 'warning'
 */
function addLogEntry(logBoxId, message, type = 'info') {
    const logBox = document.getElementById(logBoxId);
    if (!logBox) return;
    
    const entry = document.createElement('div');
    entry.className = `log-entry log-${type}`;
    
    const timestamp = new Date().toLocaleTimeString();
    entry.textContent = `[${timestamp}] ${message}`;
    
    logBox.appendChild(entry);
    
    // Auto-scroll to bottom
    logBox.scrollTop = logBox.scrollHeight;
}

/**
 * Clear log box
 * @param {string} logBoxId - ID of log box element
 */
function clearLog(logBoxId) {
    const logBox = document.getElementById(logBoxId);
    if (logBox) {
        logBox.innerHTML = '';
    }
}

// ==========================================
// FORM HELPERS
// ==========================================

/**
 * Get all form values as object
 * @param {string} formId - Form element ID
 * @returns {object} Form values
 */
function getFormValues(formId) {
    const form = document.getElementById(formId);
    if (!form) return {};
    
    const formData = new FormData(form);
    const values = {};
    
    for (const [key, value] of formData.entries()) {
        values[key] = value;
    }
    
    return values;
}

/**
 * Set form values from object
 * @param {string} formId - Form element ID
 * @param {object} values - Values to set
 */
function setFormValues(formId, values) {
    const form = document.getElementById(formId);
    if (!form) return;
    
    for (const [key, value] of Object.entries(values)) {
        const input = form.querySelector(`[name="${key}"]`);
        if (input) {
            if (input.type === 'checkbox') {
                input.checked = value;
            } else {
                input.value = value;
            }
        }
    }
}

/**
 * Disable form inputs
 * @param {string} formId - Form element ID
 */
function disableForm(formId) {
    const form = document.getElementById(formId);
    if (!form) return;
    
    const inputs = form.querySelectorAll('input, select, textarea, button');
    inputs.forEach(input => input.disabled = true);
}

/**
 * Enable form inputs
 * @param {string} formId - Form element ID
 */
function enableForm(formId) {
    const form = document.getElementById(formId);
    if (!form) return;
    
    const inputs = form.querySelectorAll('input, select, textarea, button');
    inputs.forEach(input => input.disabled = false);
}

// ==========================================
// FORMATTING HELPERS
// ==========================================

/**
 * Format bytes to human-readable string
 * @param {number} bytes - Bytes to format
 * @param {number} decimals - Number of decimal places
 * @returns {string} Formatted string (e.g., "1.5 GB")
 */
function formatBytes(bytes, decimals = 1) {
    if (bytes === 0) return '0 Bytes';
    
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB', 'TB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    
    return parseFloat((bytes / Math.pow(k, i)).toFixed(decimals)) + ' ' + sizes[i];
}

/**
 * Format seconds to HH:MM:SS
 * @param {number} seconds - Seconds to format
 * @returns {string} Formatted time string
 */
function formatTime(seconds) {
    const hours = Math.floor(seconds / 3600);
    const minutes = Math.floor((seconds % 3600) / 60);
    const secs = Math.floor(seconds % 60);
    
    return [hours, minutes, secs]
        .map(v => v.toString().padStart(2, '0'))
        .join(':');
}

/**
 * Format percentage
 * @param {number} value - Value (0-100)
 * @param {number} decimals - Decimal places
 * @returns {string} Formatted percentage
 */
function formatPercent(value, decimals = 0) {
    return value.toFixed(decimals) + '%';
}

// ==========================================
// VALIDATION HELPERS
// ==========================================

/**
 * Validate file path
 * @param {string} path - Path to validate
 * @returns {boolean} True if valid
 */
function isValidPath(path) {
    if (!path || path.trim() === '') return false;
    
    // Basic path validation - just check it's not empty and has some structure
    return path.length > 0 && (path.includes('/') || path.includes('\\') || path.includes(':'));
}

/**
 * Validate number is in range
 * @param {number} value - Value to check
 * @param {number} min - Minimum value
 * @param {number} max - Maximum value
 * @returns {boolean} True if in range
 */
function isInRange(value, min, max) {
    return value >= min && value <= max;
}

// ==========================================
// PROGRESS BAR HELPERS
// ==========================================

/**
 * Update progress bar
 * @param {string} progressBarId - Progress bar element ID
 * @param {number} percent - Progress percentage (0-100)
 * @param {string} text - Optional text to display
 */
function updateProgressBar(progressBarId, percent, text = null) {
    const progressBar = document.getElementById(progressBarId);
    if (!progressBar) return;
    
    progressBar.style.width = percent + '%';
    
    if (text !== null) {
        const textElement = document.getElementById(progressBarId + '-text');
        if (textElement) {
            textElement.textContent = text;
        }
    }
}

/**
 * Reset progress bar
 * @param {string} progressBarId - Progress bar element ID
 */
function resetProgressBar(progressBarId) {
    updateProgressBar(progressBarId, 0, '0%');
}

// ==========================================
// BUTTON STATE HELPERS
// ==========================================

/**
 * Enable button
 * @param {string} buttonId - Button element ID
 */
function enableButton(buttonId) {
    const button = document.getElementById(buttonId);
    if (button) {
        button.disabled = false;
    }
}

/**
 * Disable button
 * @param {string} buttonId - Button element ID
 */
function disableButton(buttonId) {
    const button = document.getElementById(buttonId);
    if (button) {
        button.disabled = true;
    }
}

/**
 * Set button loading state
 * @param {string} buttonId - Button element ID
 * @param {boolean} loading - True to show loading state
 * @param {string} originalText - Original button text to restore
 */
function setButtonLoading(buttonId, loading, originalText = null) {
    const button = document.getElementById(buttonId);
    if (!button) return;
    
    if (loading) {
        button.dataset.originalText = button.textContent;
        button.textContent = '⏳ Loading...';
        button.disabled = true;
    } else {
        button.textContent = originalText || button.dataset.originalText || button.textContent;
        button.disabled = false;
    }
}

// ==========================================
// STATUS INDICATOR HELPERS
// ==========================================

/**
 * Update status indicator
 * @param {string} indicatorId - Indicator element ID
 * @param {string} status - Status: 'stopped', 'running', 'error', 'warning'
 * @param {string} text - Optional text to display
 */
function updateStatusIndicator(indicatorId, status, text = null) {
    const indicator = document.getElementById(indicatorId);
    if (!indicator) return;
    
    const dot = indicator.querySelector('.status-dot');
    if (dot) {
        dot.className = `status-dot status-${status}`;
    }
    
    if (text) {
        const textEl = indicator.querySelector('.status-text');
        if (textEl) {
            textEl.textContent = text;
        }
    }
}

// ==========================================
// DROPDOWN HELPERS
// ==========================================

/**
 * Populate dropdown with options
 * @param {string} selectId - Select element ID
 * @param {Array} options - Array of {value, text} objects
 * @param {string} placeholder - Placeholder option text
 */
function populateDropdown(selectId, options, placeholder = '-- Select --') {
    const select = document.getElementById(selectId);
    if (!select) return;
    
    // Clear existing options
    select.innerHTML = '';
    
    // Add placeholder
    const placeholderOption = document.createElement('option');
    placeholderOption.value = '';
    placeholderOption.textContent = placeholder;
    select.appendChild(placeholderOption);
    
    // Add options
    options.forEach(option => {
        const optionEl = document.createElement('option');
        optionEl.value = option.value;
        optionEl.textContent = option.text;
        select.appendChild(optionEl);
    });
}

/**
 * Get selected dropdown value
 * @param {string} selectId - Select element ID
 * @returns {string} Selected value
 */
function getDropdownValue(selectId) {
    const select = document.getElementById(selectId);
    return select ? select.value : '';
}

/**
 * Set selected dropdown value
 * @param {string} selectId - Select element ID
 * @param {string} value - Value to select
 */
function setDropdownValue(selectId, value) {
    const select = document.getElementById(selectId);
    if (select) {
        select.value = value;
    }
}

// ==========================================
// FILE PATH HELPERS (Simulated - browser limitations)
// ==========================================

/**
 * Simulate file browser (note: browser can't actually browse files)
 * Shows input prompt as fallback
 * @param {string} inputId - Input element ID to update
 * @param {string} title - Dialog title
 */
function browseFilePath(inputId, title = 'Enter path') {
    const path = prompt(title + '\nEnter the full path:');
    if (path) {
        const input = document.getElementById(inputId);
        if (input) {
            input.value = path;
        }
    }
}

// ==========================================
// INITIALIZATION
// ==========================================

console.log('✓ Utils.js loaded');
