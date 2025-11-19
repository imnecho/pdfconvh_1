// PURPOSE: System monitoring - handles real-time polling of GPU VRAM, RAM usage, GPU temperature, and throttle status with automatic UI updates every second
// DEPENDENCIES: utils.js (apiGet, formatBytes, formatPercent)
// VERSION: 1.0.0
// DATE/TIME: 2025-11-03 19:30:00
// DIRECTORY: frontend/static/js/
// NAME OF FILE: monitoring.js
// ENVIRONMENT: Browser JavaScript

// ==========================================
// MONITORING CONFIGURATION
// ==========================================

let monitoringInterval = null;
const MONITORING_INTERVAL_MS = 1000; // Update every 1 second

// ==========================================
// MAIN MONITORING FUNCTION
// ==========================================

/**
 * Start real-time system monitoring
 */
function startMonitoring() {
    if (monitoringInterval) {
        return; // Already running
    }
    
    // Initial update
    updateMonitoringStats();
    
    // Start interval
    monitoringInterval = setInterval(() => {
        updateMonitoringStats();
    }, MONITORING_INTERVAL_MS);
    
    console.log('✓ Monitoring started (1s interval)');
}

/**
 * Stop real-time system monitoring
 */
function stopMonitoring() {
    if (monitoringInterval) {
        clearInterval(monitoringInterval);
        monitoringInterval = null;
        console.log('✓ Monitoring stopped');
    }
}

/**
 * Update monitoring statistics from API
 */
async function updateMonitoringStats() {
    try {
        const stats = await apiGet('/api/monitoring/stats');
        
        // Update VRAM
        if (stats.vram_used !== undefined && stats.vram_total !== undefined) {
            updateVRAMDisplay(stats.vram_used, stats.vram_total);
        }
        
        // Update RAM
        if (stats.ram_used !== undefined && stats.ram_total !== undefined) {
            updateRAMDisplay(stats.ram_used, stats.ram_total);
        }
        
        // Update GPU Temperature
        if (stats.gpu_temp !== undefined) {
            updateGPUTempDisplay(stats.gpu_temp);
        }
        
        // Update Throttle Status
        if (stats.throttle_status !== undefined) {
            updateThrottleDisplay(stats.throttle_status);
        }
        
    } catch (error) {
        // Don't spam console with errors - monitoring will continue
        console.debug('Monitoring update failed:', error.message);
    }
}

// ==========================================
// VRAM DISPLAY
// ==========================================

/**
 * Update VRAM usage display
 * @param {number} used - VRAM used in bytes
 * @param {number} total - Total VRAM in bytes
 */
function updateVRAMDisplay(used, total) {
    const bar = document.getElementById('vram-bar');
    const text = document.getElementById('vram-text');
    
    if (!bar || !text) return;
    
    // Calculate percentage
    const percent = total > 0 ? (used / total) * 100 : 0;
    
    // Update progress bar
    bar.style.width = percent + '%';
    
    // Update color based on usage
    bar.className = 'progress-bar progress-vram';
    if (percent > 90) {
        bar.classList.add('progress-critical');
    } else if (percent > 70) {
        bar.classList.add('progress-warning');
    }
    
    // Update text
    const usedMB = Math.round(used / (1024 * 1024));
    const totalMB = Math.round(total / (1024 * 1024));
    text.textContent = `${usedMB} MB / ${totalMB} MB (${percent.toFixed(1)}%)`;
}

// ==========================================
// RAM DISPLAY
// ==========================================

/**
 * Update RAM usage display
 * @param {number} used - RAM used in bytes
 * @param {number} total - Total RAM in bytes
 */
function updateRAMDisplay(used, total) {
    const bar = document.getElementById('ram-bar');
    const text = document.getElementById('ram-text');
    
    if (!bar || !text) return;
    
    // Calculate percentage
    const percent = total > 0 ? (used / total) * 100 : 0;
    
    // Update progress bar
    bar.style.width = percent + '%';
    
    // Update color based on usage
    bar.className = 'progress-bar progress-ram';
    if (percent > 90) {
        bar.classList.add('progress-critical');
    } else if (percent > 80) {
        bar.classList.add('progress-warning');
    }
    
    // Update text
    const usedGB = (used / (1024 * 1024 * 1024)).toFixed(1);
    const totalGB = (total / (1024 * 1024 * 1024)).toFixed(1);
    text.textContent = `${usedGB} GB / ${totalGB} GB (${percent.toFixed(1)}%)`;
}

// ==========================================
// GPU TEMPERATURE DISPLAY
// ==========================================

/**
 * Update GPU temperature display
 * @param {number} temp - Temperature in Celsius
 */
function updateGPUTempDisplay(temp) {
    const tempEl = document.getElementById('gpu-temp');
    const displayEl = tempEl ? tempEl.closest('.temp-display') : null;
    
    if (!tempEl) return;
    
    // Update temperature value
    if (temp !== null && temp !== undefined && temp >= 0) {
        tempEl.textContent = Math.round(temp);
        
        // Update color based on temperature
        if (displayEl) {
            displayEl.className = 'temp-display';
            
            if (temp >= 85) {
                displayEl.classList.add('temp-critical');
            } else if (temp >= 79) {
                displayEl.classList.add('temp-warning');
            } else if (temp >= 70) {
                displayEl.classList.add('temp-elevated');
            } else {
                displayEl.classList.add('temp-normal');
            }
        }
    } else {
        tempEl.textContent = '--';
        if (displayEl) {
            displayEl.className = 'temp-display temp-unavailable';
        }
    }
}

// ==========================================
// THROTTLE STATUS DISPLAY
// ==========================================

/**
 * Update throttle status display
 * @param {string} status - Throttle status: 'normal', 'throttling', 'paused'
 */
function updateThrottleDisplay(status) {
    const statusEl = document.getElementById('throttle-status');
    if (!statusEl) return;
    
    // Update text and styling based on status
    switch (status) {
        case 'normal':
            statusEl.textContent = 'Normal';
            statusEl.className = 'status-display status-normal';
            break;
            
        case 'throttling':
            statusEl.textContent = '⚠️ Throttling';
            statusEl.className = 'status-display status-warning';
            break;
            
        case 'paused':
            statusEl.textContent = '🛑 Paused (Cooling)';
            statusEl.className = 'status-display status-error';
            break;
            
        default:
            statusEl.textContent = status;
            statusEl.className = 'status-display';
    }
}

// ==========================================
// STATISTICS HELPERS
// ==========================================

/**
 * Update statistics display
 * @param {object} stats - Statistics object
 */
function updateStatistics(stats) {
    // Files processed
    const filesProcessed = document.getElementById('files-processed');
    if (filesProcessed && stats.files_processed !== undefined && stats.total_files !== undefined) {
        filesProcessed.textContent = `${stats.files_processed} / ${stats.total_files}`;
    }
    
    // Success rate
    const successRate = document.getElementById('success-rate');
    if (successRate && stats.success_rate !== undefined) {
        successRate.textContent = stats.success_rate.toFixed(1) + '%';
    }
    
    // Total time
    const totalTime = document.getElementById('total-time');
    if (totalTime && stats.total_time !== undefined) {
        totalTime.textContent = formatTime(stats.total_time);
    }
    
    // Average time per file
    const avgTime = document.getElementById('avg-time');
    if (avgTime && stats.avg_time !== undefined) {
        avgTime.textContent = formatTime(stats.avg_time);
    }
    
    // Throttle events
    const throttleEvents = document.getElementById('throttle-events');
    if (throttleEvents && stats.throttle_events !== undefined) {
        throttleEvents.textContent = stats.throttle_events;
    }
}

/**
 * Reset statistics display to zero
 */
function resetStatistics() {
    const filesProcessed = document.getElementById('files-processed');
    const successRate = document.getElementById('success-rate');
    const totalTime = document.getElementById('total-time');
    const avgTime = document.getElementById('avg-time');
    const throttleEvents = document.getElementById('throttle-events');
    
    if (filesProcessed) filesProcessed.textContent = '0 / 0';
    if (successRate) successRate.textContent = '0%';
    if (totalTime) totalTime.textContent = '00:00:00';
    if (avgTime) avgTime.textContent = '--:--:--';
    if (throttleEvents) throttleEvents.textContent = '0';
}

// ==========================================
// INITIALIZATION
// ==========================================

// Start monitoring when page loads
document.addEventListener('DOMContentLoaded', function() {
    // Initialize displays with zero/default values
    updateVRAMDisplay(0, 1);
    updateRAMDisplay(0, 1);
    updateGPUTempDisplay(null);
    updateThrottleDisplay('normal');
    resetStatistics();
    
    // Start monitoring
    startMonitoring();
    
    console.log('✓ monitoring.js loaded');
});

// Stop monitoring when page unloads
window.addEventListener('beforeunload', function() {
    stopMonitoring();
});
