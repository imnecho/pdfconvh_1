# PURPOSE: Temperature-based throttling controller for GPU protection during PDF conversion
# DEPENDENCIES: system_monitor.py, math, time, Python 3.10+
# VERSION: 1.0.0
# DATE/TIME: 2025-11-01 17:00:00
# DIRECTORY: extensions/pdf_to_markdown_converter/script_files/script_monitoring/
# NAME OF FILE: throttle_controller.py
# ENVIRONMENT: text-generation-webui environment (requires NVIDIA GPU monitoring)
# SEQUENCE DIAGRAM:
# sequenceDiagram
#     participant ConversionEngine
#     participant ThrottleController
#     participant SystemMonitor
#     participant Time
#     ConversionEngine->>ThrottleController: __init__(config, monitor)
#     ThrottleController->>ThrottleController: load_thresholds
#     ThrottleController-->>ConversionEngine: initialized
#     ConversionEngine->>ThrottleController: check_and_throttle()
#     ThrottleController->>SystemMonitor: get_gpu_temperature()
#     SystemMonitor-->>ThrottleController: temp_celsius
#     ThrottleController->>ThrottleController: evaluate_temperature(temp)
#     ThrottleController->>ThrottleController: determine_action(temp)
#     alt Temperature > 85°C
#         ThrottleController->>ThrottleController: action = PAUSE
#         ThrottleController->>ConversionEngine: ThrottleAction(PAUSE, reason)
#         ConversionEngine->>ThrottleController: wait_for_cooldown()
#         ThrottleController->>SystemMonitor: get_gpu_temperature() [loop]
#         SystemMonitor-->>ThrottleController: current_temp
#         ThrottleController->>ThrottleController: check if temp < cooldown_target
#         ThrottleController->>Time: sleep(check_interval)
#         Time-->>ThrottleController: wake
#         Note over ThrottleController: Loop until temp < 79°C
#         ThrottleController-->>ConversionEngine: cooldown_complete
#     else Temperature > 79°C
#         ThrottleController->>ThrottleController: action = DELAY
#         ThrottleController->>ThrottleController: calculate_delay(temp)
#         ThrottleController->>ThrottleController: delay = log2(temp-78) * base_delay
#         ThrottleController->>ConversionEngine: ThrottleAction(DELAY, delay_seconds)
#         ConversionEngine->>Time: sleep(delay_seconds)
#         Time-->>ConversionEngine: wake
#     else Temperature <= 79°C
#         ThrottleController->>ThrottleController: action = CONTINUE
#         ThrottleController-->>ConversionEngine: ThrottleAction(CONTINUE, 0)
#     end
#     ConversionEngine->>ThrottleController: get_throttle_stats()
#     ThrottleController-->>ConversionEngine: statistics_dict
#
# FLOWCHART DIAGRAM:
# flowchart TD
#     Start[check_and_throttle called] --> GetTemp[Get GPU temperature]
#     GetTemp --> UpdateStats[Update check count]
#     UpdateStats --> CheckTemp{Temperature?}
#     CheckTemp -->|temp > 85°C| CriticalTemp[CRITICAL: Pause conversion]
#     CheckTemp -->|79°C < temp <= 85°C| HighTemp[HIGH: Apply delay]
#     CheckTemp -->|temp <= 79°C| SafeTemp[SAFE: Continue]
#     
#     CriticalTemp --> RecordPause[Record pause event]
#     RecordPause --> CreatePauseAction[Create ThrottleAction PAUSE]
#     CreatePauseAction --> ReturnPause[Return to caller]
#     ReturnPause --> CallerPause[Caller calls wait_for_cooldown]
#     CallerPause --> CooldownLoop[Start cooldown loop]
#     CooldownLoop --> CheckCurrent[Get current temperature]
#     CheckCurrent --> BelowTarget{temp < 79°C?}
#     BelowTarget -->|No| LogWaiting[Log waiting status]
#     LogWaiting --> SleepInterval[Sleep check_interval]
#     SleepInterval --> CooldownLoop
#     BelowTarget -->|Yes| LogCooldown[Log cooldown complete]
#     LogCooldown --> RecordCooldownTime[Record total cooldown time]
#     RecordCooldownTime --> ReturnCooldown[Return to caller]
#     
#     HighTemp --> CalcDelay[Calculate logarithmic delay]
#     CalcDelay --> Formula[delay = log2 temp-78 × base_delay]
#     Formula --> RecordDelay[Record delay event]
#     RecordDelay --> CreateDelayAction[Create ThrottleAction DELAY]
#     CreateDelayAction --> ReturnDelay[Return delay seconds]
#     
#     SafeTemp --> RecordContinue[Record continue event]
#     RecordContinue --> CreateContinueAction[Create ThrottleAction CONTINUE]
#     CreateContinueAction --> ReturnContinue[Return 0 delay]
#     
#     ReturnCooldown --> End[Conversion continues]
#     ReturnDelay --> End
#     ReturnContinue --> End
#
# --- CHANGELOG (latest 10 changes) ---
# [25.11.01] Initial creation - temperature-based throttling system
# [25.11.01] Implemented PAUSE action for critical temperatures >85°C
# [25.11.01] Implemented DELAY action with logarithmic scaling for 79-85°C range
# [25.11.01] Implemented CONTINUE action for safe temperatures <=79°C
# [25.11.01] Added wait_for_cooldown method with configurable check interval
# [25.11.01] Implemented comprehensive statistics tracking
# [25.11.01] Added temperature history tracking for analysis
# [25.11.01] Implemented FAIL FAST philosophy with clear error messages
# [25.11.01] Added extensive logging for debugging throttle behavior
# [25.11.01] Implemented JigSaw coding - portable throttling module

import logging
import time
import math
from typing import Dict, Any, Optional, List
from dataclasses import dataclass
from enum import Enum


class ThrottleAction(Enum):
    """Actions that can be taken based on temperature"""
    CONTINUE = "continue"      # Temperature safe, no action needed
    DELAY = "delay"            # Apply delay before next operation
    PAUSE = "pause"            # Pause all operations until cooldown


@dataclass
class ThrottleDecision:
    """Decision made by throttle controller"""
    action: ThrottleAction
    delay_seconds: float
    current_temp: float
    reason: str
    timestamp: float


@dataclass
class ThrottleStats:
    """Statistics for throttling operations"""
    total_checks: int = 0
    continue_events: int = 0
    delay_events: int = 0
    pause_events: int = 0
    total_delay_time: float = 0.0
    total_pause_time: float = 0.0
    max_temperature_seen: float = 0.0
    min_temperature_seen: float = 999.0
    avg_temperature: float = 0.0
    temperature_samples: int = 0


class ThrottleController:
    """
    Temperature-based throttling controller for GPU protection.
    
    Implements three-tier throttling strategy:
    1. CONTINUE (temp <= 79°C): No action, safe to proceed
    2. DELAY (79°C < temp <= 85°C): Apply logarithmic delay
    3. PAUSE (temp > 85°C): Pause until temperature drops below 79°C
    
    This module implements JigSaw coding philosophy:
    - Portable: Can be used with any GPU-intensive task
    - Independent: Only depends on config_manager and system_monitor
    - Project-agnostic: No assumptions about parent project
    
    Error handling philosophy:
    - FAIL FAST: Raises exceptions if monitoring fails
    - Clear errors: Descriptive messages explain what's wrong
    - No silent failures: All errors logged and raised
    """
    
    # classDiagram
    #     class ThrottleController {
    #         -config_manager: ConfigManager
    #         -system_monitor: SystemMonitor
    #         -logger: Logger
    #         -throttle_temp: float
    #         -pause_temp: float
    #         -cooldown_target: float
    #         -base_delay: float
    #         -check_interval: float
    #         -stats: ThrottleStats
    #         -temperature_history: List
    #         -last_decision: ThrottleDecision
    #         +__init__(config_manager, system_monitor)
    #         +check_and_throttle() ThrottleDecision
    #         +wait_for_cooldown(max_wait_seconds) float
    #         +calculate_delay(temperature) float
    #         +should_pause(temperature) bool
    #         +should_delay(temperature) bool
    #         +get_throttle_stats() Dict
    #         +get_temperature_history(limit) List
    #         +reset_statistics() None
    #         -_determine_action(temperature) ThrottleAction
    #         -_update_statistics(decision) None
    #         -_record_temperature(temperature) None
    #         -_calculate_logarithmic_delay(temperature) float
    #     }
    #     class ThrottleAction {
    #         <<enumeration>>
    #         CONTINUE
    #         DELAY
    #         PAUSE
    #     }
    #     class ThrottleDecision {
    #         +action: ThrottleAction
    #         +delay_seconds: float
    #         +current_temp: float
    #         +reason: str
    #         +timestamp: float
    #     }
    #     class ThrottleStats {
    #         +total_checks: int
    #         +continue_events: int
    #         +delay_events: int
    #         +pause_events: int
    #         +total_delay_time: float
    #         +total_pause_time: float
    #         +max_temperature_seen: float
    #         +min_temperature_seen: float
    #         +avg_temperature: float
    #     }
    #     class SystemMonitor {
    #         +get_gpu_temperature() float
    #     }
    #     class ConfigManager {
    #         +get_config() Dict
    #     }
    #     ThrottleController --> ThrottleAction
    #     ThrottleController --> ThrottleDecision
    #     ThrottleController --> ThrottleStats
    #     ThrottleController --> SystemMonitor
    #     ThrottleController --> ConfigManager
    
    def __init__(self, config_manager, system_monitor):
        """
        Initialize throttle controller with configuration and system monitor.
        
        Args:
            config_manager: ConfigManager instance for accessing configuration
            system_monitor: SystemMonitor instance for temperature readings
        
        Raises:
            RuntimeError: If system_monitor is not initialized
        """
        self.logger = logging.getLogger(__name__)
        self.config_manager = config_manager
        self.system_monitor = system_monitor
        
        # Validate system monitor is initialized
        if not system_monitor.is_initialized():
            error_msg = """
CRITICAL ERROR: SystemMonitor not initialized

ThrottleController requires an initialized SystemMonitor to read GPU temperatures.

SOLUTION:
1. Initialize SystemMonitor first: system_monitor.initialize_nvidia_smi()
2. Then create ThrottleController

EXAMPLE:
    system_monitor = SystemMonitor(config_manager)
    system_monitor.initialize_nvidia_smi()
    throttle_controller = ThrottleController(config_manager, system_monitor)
            """
            self.logger.error(error_msg)
            raise RuntimeError("SystemMonitor not initialized - cannot create ThrottleController")
        
        # Load configuration
        config = config_manager.get_config()
        monitoring_config = config.get('monitoring', {})
        
        # Temperature thresholds (Celsius)
        self.throttle_temp = monitoring_config.get('throttle_temperature', 79)
        self.pause_temp = monitoring_config.get('pause_temperature', 85)
        self.cooldown_target = monitoring_config.get('cooldown_target', 79)
        
        # Throttle parameters
        self.base_delay = monitoring_config.get('base_delay_seconds', 2.0)
        self.check_interval = monitoring_config.get('check_interval_seconds', 5)
        
        # Statistics
        self.stats = ThrottleStats()
        
        # Temperature history (for analysis)
        self.temperature_history: List[Dict[str, float]] = []
        self.max_history_size = 100
        
        # Last decision made
        self.last_decision: Optional[ThrottleDecision] = None
        
        self.logger.info(
            f"ThrottleController initialized - "
            f"Throttle: {self.throttle_temp}°C, "
            f"Pause: {self.pause_temp}°C, "
            f"Cooldown Target: {self.cooldown_target}°C"
        )
        
        # Validate configuration
        if self.throttle_temp >= self.pause_temp:
            self.logger.warning(
                f"Configuration issue: throttle_temperature ({self.throttle_temp}°C) "
                f"should be less than pause_temperature ({self.pause_temp}°C)"
            )
        
        if self.cooldown_target > self.throttle_temp:
            self.logger.warning(
                f"Configuration issue: cooldown_target ({self.cooldown_target}°C) "
                f"should be less than or equal to throttle_temperature ({self.throttle_temp}°C)"
            )
    
    def check_and_throttle(self) -> ThrottleDecision:
        """
        Check GPU temperature and determine throttling action.
        
        This is the main method called before GPU-intensive operations.
        
        Returns:
            ThrottleDecision: Decision object with action and parameters
        
        Raises:
            RuntimeError: If temperature reading fails
        
        Example:
            decision = throttle_controller.check_and_throttle()
            if decision.action == ThrottleAction.PAUSE:
                throttle_controller.wait_for_cooldown()
            elif decision.action == ThrottleAction.DELAY:
                time.sleep(decision.delay_seconds)
            # else CONTINUE, no action needed
        """
        try:
            # Get current GPU temperature
            current_temp = self.system_monitor.get_gpu_temperature()
            
            # Record temperature in history
            self._record_temperature(current_temp)
            
            # Determine action based on temperature
            action = self._determine_action(current_temp)
            
            # Calculate delay if needed
            delay_seconds = 0.0
            reason = ""
            
            if action == ThrottleAction.PAUSE:
                reason = f"Critical temperature {current_temp}°C > {self.pause_temp}°C - pausing conversion"
                self.logger.warning(f"🚨 PAUSE: {reason}")
                
            elif action == ThrottleAction.DELAY:
                delay_seconds = self.calculate_delay(current_temp)
                reason = f"High temperature {current_temp}°C - applying {delay_seconds:.1f}s delay"
                self.logger.info(f"⏸️ DELAY: {reason}")
                
            else:  # CONTINUE
                reason = f"Safe temperature {current_temp}°C - continuing"
                self.logger.debug(f"✓ CONTINUE: {reason}")
            
            # Create decision
            decision = ThrottleDecision(
                action=action,
                delay_seconds=delay_seconds,
                current_temp=current_temp,
                reason=reason,
                timestamp=time.time()
            )
            
            # Update statistics
            self._update_statistics(decision)
            
            # Store last decision
            self.last_decision = decision
            
            return decision
            
        except Exception as e:
            error_msg = f"""
ERROR: Failed to check temperature for throttling

Error: {str(e)}

This is a critical error that prevents GPU protection.
The conversion cannot proceed safely without temperature monitoring.

IMMEDIATE ACTIONS:
1. Check SystemMonitor status
2. Verify GPU is responding
3. Check nvidia-smi manually
4. Restart system if GPU unresponsive

DEBUGGING:
- Error: {e}
- System Monitor Initialized: {self.system_monitor.is_initialized()}
            """
            self.logger.error(error_msg)
            raise RuntimeError(f"Temperature check failed: {e}")
    
    def wait_for_cooldown(self, max_wait_seconds: float = 600) -> float:
        """
        Wait for GPU to cool down below target temperature.
        
        This method blocks until temperature drops below cooldown_target
        or max_wait_seconds is exceeded.
        
        Args:
            max_wait_seconds: Maximum time to wait (default 10 minutes)
        
        Returns:
            float: Total time waited in seconds
        
        Raises:
            RuntimeError: If max wait time exceeded
            RuntimeError: If temperature reading fails
        """
        start_time = time.time()
        wait_count = 0
        
        self.logger.warning(
            f"⏳ Starting cooldown wait - Target: {self.cooldown_target}°C, "
            f"Max wait: {max_wait_seconds}s"
        )
        
        while True:
            # Check if we've exceeded max wait time
            elapsed = time.time() - start_time
            if elapsed > max_wait_seconds:
                error_msg = f"""
ERROR: GPU cooldown timeout exceeded

Maximum wait time of {max_wait_seconds}s exceeded while waiting for GPU to cool down.

Current situation:
- Wait time: {elapsed:.1f}s
- Target temperature: {self.cooldown_target}°C
- Max wait time: {max_wait_seconds}s

POSSIBLE CAUSES:
1. GPU cooling system failure
2. Ambient temperature too high
3. GPU under continuous load from other processes
4. Thermal paste degraded
5. Dust buildup in cooling system

IMMEDIATE ACTIONS:
1. Stop text-generation-webui
2. Check GPU temperature: nvidia-smi
3. Inspect GPU cooling system
4. Check ambient room temperature
5. Close other GPU-intensive applications
6. Consider improving case airflow

CRITICAL: Do not continue conversion - GPU may be damaged by overheating!
                """
                self.logger.error(error_msg)
                raise RuntimeError(f"GPU cooldown timeout after {elapsed:.1f}s")
            
            # Get current temperature
            try:
                current_temp = self.system_monitor.get_gpu_temperature()
            except Exception as e:
                error_msg = f"""
ERROR: Failed to read temperature during cooldown

Error: {str(e)}

Cannot verify if GPU has cooled down without temperature reading.

IMMEDIATE ACTIONS:
1. Check nvidia-smi manually
2. Verify GPU is responding
3. Check system logs for GPU errors
4. Consider restarting system

Time waited so far: {elapsed:.1f}s
                """
                self.logger.error(error_msg)
                raise RuntimeError(f"Temperature read failed during cooldown: {e}")
            
            # Check if we've reached target
            if current_temp < self.cooldown_target:
                total_wait = time.time() - start_time
                self.logger.info(
                    f"✅ Cooldown complete - Temperature: {current_temp}°C "
                    f"(target: {self.cooldown_target}°C), "
                    f"Time waited: {total_wait:.1f}s"
                )
                
                # Update statistics
                self.stats.total_pause_time += total_wait
                
                return total_wait
            
            # Log waiting status
            wait_count += 1
            if wait_count % 6 == 0:  # Log every ~30 seconds
                self.logger.info(
                    f"⏳ Still waiting for cooldown - "
                    f"Current: {current_temp}°C, "
                    f"Target: {self.cooldown_target}°C, "
                    f"Elapsed: {elapsed:.1f}s"
                )
            
            # Wait before next check
            time.sleep(self.check_interval)
    
    def calculate_delay(self, temperature: float) -> float:
        """
        Calculate logarithmic delay based on temperature.
        
        Formula: delay = log2(temp - (throttle_temp - 1)) × base_delay
        
        This provides:
        - Small delays for temperatures just above threshold
        - Exponentially increasing delays as temperature rises
        - Smooth progression without abrupt changes
        
        Args:
            temperature: Current GPU temperature in Celsius
        
        Returns:
            float: Delay in seconds (minimum 0)
        
        Example:
            At 79°C threshold with 2.0s base_delay:
            - 79°C: 0.0s (no delay)
            - 80°C: 2.0s (log2(1) = 0, but we add base_delay)
            - 81°C: 2.8s (log2(2) × 2.0 = 2.0s)
            - 83°C: 4.0s (log2(4) × 2.0 = 4.0s)
            - 85°C: 5.2s (log2(6) × 2.0 = 5.2s)
        """
        if temperature <= self.throttle_temp:
            return 0.0
        
        # Logarithmic scaling
        temp_delta = temperature - (self.throttle_temp - 1)
        delay = math.log2(temp_delta) * self.base_delay
        
        # Ensure minimum delay for temperatures above threshold
        if delay < self.base_delay:
            delay = self.base_delay
        
        return round(delay, 2)
    
    def should_pause(self, temperature: float) -> bool:
        """
        Check if temperature requires pausing operations.
        
        Args:
            temperature: GPU temperature in Celsius
        
        Returns:
            bool: True if temperature exceeds pause threshold
        """
        return temperature > self.pause_temp
    
    def should_delay(self, temperature: float) -> bool:
        """
        Check if temperature requires delay.
        
        Args:
            temperature: GPU temperature in Celsius
        
        Returns:
            bool: True if temperature is in delay range
        """
        return self.throttle_temp < temperature <= self.pause_temp
    
    def get_throttle_stats(self) -> Dict[str, Any]:
        """
        Get comprehensive throttling statistics.
        
        Returns:
            dict: Statistics about throttling operations
        """
        return {
            'total_checks': self.stats.total_checks,
            'continue_events': self.stats.continue_events,
            'delay_events': self.stats.delay_events,
            'pause_events': self.stats.pause_events,
            'total_delay_time_seconds': round(self.stats.total_delay_time, 2),
            'total_pause_time_seconds': round(self.stats.total_pause_time, 2),
            'total_throttle_time_seconds': round(
                self.stats.total_delay_time + self.stats.total_pause_time, 2
            ),
            'max_temperature_seen': round(self.stats.max_temperature_seen, 2),
            'min_temperature_seen': round(self.stats.min_temperature_seen, 2),
            'avg_temperature': round(self.stats.avg_temperature, 2),
            'temperature_samples': self.stats.temperature_samples,
            'configuration': {
                'throttle_temperature': self.throttle_temp,
                'pause_temperature': self.pause_temp,
                'cooldown_target': self.cooldown_target,
                'base_delay_seconds': self.base_delay,
                'check_interval_seconds': self.check_interval
            },
            'last_decision': {
                'action': self.last_decision.action.value if self.last_decision else None,
                'temperature': self.last_decision.current_temp if self.last_decision else None,
                'delay_seconds': self.last_decision.delay_seconds if self.last_decision else None,
                'reason': self.last_decision.reason if self.last_decision else None,
                'timestamp': self.last_decision.timestamp if self.last_decision else None
            }
        }
    
    def get_temperature_history(self, limit: int = 50) -> List[Dict[str, float]]:
        """
        Get recent temperature history.
        
        Args:
            limit: Maximum number of entries to return
        
        Returns:
            list: List of temperature readings with timestamps
        """
        return self.temperature_history[-limit:]
    
    def reset_statistics(self) -> None:
        """
        Reset all statistics counters.
        
        Useful for starting fresh statistics for a new conversion batch.
        """
        self.stats = ThrottleStats()
        self.temperature_history = []
        self.logger.info("Throttle statistics reset")
    
    def _determine_action(self, temperature: float) -> ThrottleAction:
        """
        Determine throttling action based on temperature.
        
        Args:
            temperature: Current GPU temperature
        
        Returns:
            ThrottleAction: Action to take
        """
        if self.should_pause(temperature):
            return ThrottleAction.PAUSE
        elif self.should_delay(temperature):
            return ThrottleAction.DELAY
        else:
            return ThrottleAction.CONTINUE
    
    def _update_statistics(self, decision: ThrottleDecision) -> None:
        """
        Update statistics based on throttle decision.
        
        Args:
            decision: The throttle decision made
        """
        # Update check count
        self.stats.total_checks += 1
        
        # Update action counts
        if decision.action == ThrottleAction.CONTINUE:
            self.stats.continue_events += 1
        elif decision.action == ThrottleAction.DELAY:
            self.stats.delay_events += 1
            self.stats.total_delay_time += decision.delay_seconds
        elif decision.action == ThrottleAction.PAUSE:
            self.stats.pause_events += 1
        
        # Update temperature statistics
        temp = decision.current_temp
        if temp > self.stats.max_temperature_seen:
            self.stats.max_temperature_seen = temp
        if temp < self.stats.min_temperature_seen:
            self.stats.min_temperature_seen = temp
        
        # Update average temperature (running average)
        if self.stats.temperature_samples == 0:
            self.stats.avg_temperature = temp
        else:
            total = self.stats.avg_temperature * self.stats.temperature_samples
            self.stats.avg_temperature = (total + temp) / (self.stats.temperature_samples + 1)
        
        self.stats.temperature_samples += 1
    
    def _record_temperature(self, temperature: float) -> None:
        """
        Record temperature in history for analysis.
        
        Args:
            temperature: Current GPU temperature
        """
        entry = {
            'timestamp': time.time(),
            'temperature': temperature
        }
        
        self.temperature_history.append(entry)
        
        # Trim history if too large
        if len(self.temperature_history) > self.max_history_size:
            self.temperature_history = self.temperature_history[-self.max_history_size:]
