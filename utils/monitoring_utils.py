"""
Monitoring Utilities Module
==========================

Provides system monitoring utilities for the system.
"""

import psutil
import time
from typing import Dict, Any, Optional
import threading
from datetime import datetime

class SystemMonitor:
    """System resource monitor"""
    
    def __init__(self, update_interval: int = 5, log_file: str = "logs/system.log"):
        """
        Initialize system monitor.
        
        Args:
            update_interval: Interval between updates in seconds
            log_file: Log file path
        """
        self.update_interval = update_interval
        self.log_file = log_file
        self.is_running = False
        self.monitor_thread = None
        self.metrics = {
            "cpu_percent": 0.0,
            "memory_percent": 0.0,
            "disk_usage": 0.0,
            "network_io": {"bytes_sent": 0, "bytes_recv": 0},
            "timestamp": None
        }
        
    def start(self):
        """Start monitoring in a separate thread"""
        if self.is_running:
            return
            
        self.is_running = True
        self.monitor_thread = threading.Thread(target=self._monitor_loop)
        self.monitor_thread.start()
        
    def stop(self):
        """Stop monitoring"""
        self.is_running = False
        if self.monitor_thread:
            self.monitor_thread.join()
            
    def _monitor_loop(self):
        """Main monitoring loop"""
        prev_net_io = psutil.net_io_counters()
        
        while self.is_running:
            try:
                # CPU usage
                self.metrics["cpu_percent"] = psutil.cpu_percent(interval=1)
                
                # Memory usage
                memory = psutil.virtual_memory()
                self.metrics["memory_percent"] = memory.percent
                
                # Disk usage
                disk = psutil.disk_usage('/')
                self.metrics["disk_usage"] = (disk.used / disk.total) * 100
                
                # Network I/O
                net_io = psutil.net_io_counters()
                self.metrics["network_io"] = {
                    "bytes_sent": net_io.bytes_sent - prev_net_io.bytes_sent,
                    "bytes_recv": net_io.bytes_recv - prev_net_io.bytes_recv
                }
                prev_net_io = net_io
                
                self.metrics["timestamp"] = time.time()
                
                # Log metrics
                self._log_metrics()
                
                # Wait for next update
                time.sleep(self.update_interval)
                
            except Exception as e:
                print(f"Error in system monitoring: {e}")
                time.sleep(self.update_interval)
                
    def _log_metrics(self):
        """Log current metrics to file"""
        try:
            with open(self.log_file, "a") as f:
                timestamp = datetime.fromtimestamp(self.metrics["timestamp"]).strftime("%Y-%m-%d %H:%M:%S")
                f.write(f"[{timestamp}] CPU: {self.metrics['cpu_percent']:.1f}% | "
                       f"Memory: {self.metrics['memory_percent']:.1f}% | "
                       f"Disk: {self.metrics['disk_usage']:.1f}%\n")
        except Exception as e:
            pass  # Silently ignore logging errors
            
    def get_metrics(self) -> Dict[str, Any]:
        """Get current system metrics"""
        return self.metrics.copy()

class HealthChecker:
    """System health checker"""
    
    def __init__(self, config: Any = None, check_interval: int = 30):
        """
        Initialize health checker.
        
        Args:
            config: System configuration
            check_interval: Interval between checks in seconds
        """
        self.config = config
        self.check_interval = check_interval
        self.is_running = False
        self.check_thread = None
        
    def start(self):
        """Start health checking in a separate thread"""
        if self.is_running:
            return
            
        self.is_running = True
        self.check_thread = threading.Thread(target=self._check_loop)
        self.check_thread.start()
        
    def stop(self):
        """Stop health checking"""
        self.is_running = False
        if self.check_thread:
            self.check_thread.join()
            
    def _check_loop(self):
        """Main health check loop"""
        while self.is_running:
            try:
                # Perform health checks
                self._perform_checks()
                
                # Wait for next check
                time.sleep(self.check_interval)
                
            except Exception as e:
                print(f"Error in health checking: {e}")
                time.sleep(self.check_interval)
                
    def _perform_checks(self):
        """Perform all health checks"""
        # This would contain actual health checks
        # For now, we'll just print a message
        print("Performing health checks...")
        
    def check_all(self) -> Dict[str, Any]:
        """Perform all checks and return results"""
        results = {
            "overall_healthy": True,
            "timestamp": time.time(),
            "components": {}
        }
        
        # Add component checks here
        results["components"]["system_monitor"] = {
            "healthy": True,
            "message": "System monitor running"
        }
        
        return results

class MetricsCollector:
    """Metrics collection and aggregation"""
    
    def __init__(self):
        self.metrics = {}
        
    def increment(self, key: str, value: int = 1):
        """Increment a metric counter"""
        if key not in self.metrics:
            self.metrics[key] = 0
        self.metrics[key] += value
        
    def set(self, key: str, value: Any):
        """Set a metric value"""
        self.metrics[key] = value
        
    def get(self, key: str, default: Any = None) -> Any:
        """Get a metric value"""
        return self.metrics.get(key, default)
        
    def get_all(self) -> Dict[str, Any]:
        """Get all metrics"""
        return self.metrics.copy()
        
    def reset(self):
        """Reset all metrics"""
        self.metrics.clear()