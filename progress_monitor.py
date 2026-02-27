#!/usr/bin/env python3
"""
ComfyUI Progress Monitor
Monitors queue status, VRAM/RAM usage, and generation progress
Logs with timestamps to progress.log
"""

import os
import sys
import time
import json
import threading
import requests
from datetime import datetime

try:
    import torch
    HAS_TORCH = True
except ImportError:
    HAS_TORCH = False

COMFYUI_URL = os.environ.get('COMFYUI_URL', 'http://127.0.0.1:8188')
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
LOG_FILE = os.path.join(SCRIPT_DIR, 'progress.log')
QUEUE_POLL_INTERVAL = 5
VRAM_POLL_INTERVAL = 10
PROGRESS_LOG_INTERVAL = 30
VRAM_THRESHOLD = 10

last_vram_percent = None
last_ram_percent = None

def log_message(message):
    """Write timestamped message to log file"""
    timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    log_line = f"{timestamp} - {message}\n"
    
    try:
        with open(LOG_FILE, 'a', encoding='utf-8') as f:
            f.write(log_line)
    except Exception as e:
        print(f"[LOG ERROR] {e}", file=sys.stderr)

def get_vram_memory():
    """Get VRAM usage using PyTorch API"""
    if not HAS_TORCH or not torch.cuda.is_available():
        return 0, 0, 0
    
    try:
        device = torch.cuda.current_device()
        vram_total = torch.cuda.get_device_properties(device).total_memory
        vram_used = torch.cuda.memory_allocated(device)
        vram_percent = (vram_used / vram_total * 100) if vram_total > 0 else 0
        
        return vram_total, vram_used, vram_percent
    except Exception:
        return 0, 0, 0

def get_ram_memory():
    """Get system RAM usage"""
    if not HAS_TORCH:
        return 0, 0, 0
    
    try:
        import psutil
        ram = psutil.virtual_memory()
        return ram.total, ram.used, ram.percent
    except ImportError:
        return 0, 0, 0

def check_memory_thresholds():
    """Check if VRAM/RAM has crossed 10% thresholds"""
    global last_vram_percent, last_ram_percent
    
    vram_total, vram_used, vram_percent = get_vram_memory()
    ram_total, ram_used, ram_percent = get_ram_memory()
    
    messages = []
    
    if vram_percent > 0:
        if last_vram_percent is None or (vram_percent >= last_vram_percent + VRAM_THRESHOLD):
            if last_vram_percent is not None and vram_percent < last_vram_percent:
                messages.append(f"VRAM decreased: {vram_used / 1024 / 1024:.1f}MB/{vram_total / 1024 / 1024:.1f}MB ({vram_percent:.1f}%)")
            else:
                messages.append(f"VRAM: {vram_used / 1024 / 1024:.1f}MB/{vram_total / 1024 / 1024:.1f}MB ({vram_percent:.1f}%)")
            last_vram_percent = vram_percent
    
    if ram_percent > 0:
        if last_ram_percent is None or (ram_percent >= last_ram_percent + VRAM_THRESHOLD):
            if last_ram_percent is not None and ram_percent < last_ram_percent:
                messages.append(f"RAM decreased: {ram_used / 1024 / 1024:.1f}MB/{ram_total / 1024 / 1024:.1f}MB ({ram_percent:.1f}%)")
            else:
                messages.append(f"RAM: {ram_used / 1024 / 1024:.1f}MB/{ram_total / 1024 / 1024:.1f}MB ({ram_percent:.1f}%)")
            last_ram_percent = ram_percent
    
    for msg in messages:
        log_message(msg)

def get_queue_status():
    """Get current queue status from ComfyUI API"""
    try:
        response = requests.get(f"{COMFYUI_URL}/queue", timeout=2)
        if response.status_code == 200:
            data = response.json()
            running = len(data.get('queue_running', []))
            pending = len(data.get('queue_pending', []))
            return running, pending
    except Exception:
        pass
    return None, None

def log_queue_status():
    """Log queue status"""
    running, pending = get_queue_status()
    if running is not None:
        log_message(f"Queue: {running} running, {pending} pending")

class ProgressTracker:
    """Track generation progress from node states"""
    
    def __init__(self):
        self.last_step = {}
        self.last_log_time = {}
        self.current_generation = None
    
    def get_progress_state(self):
        """Get current progress state from /queue API"""
        try:
            response = requests.get(f"{COMFYUI_URL}/queue", timeout=2)
            if response.status_code == 200:
                data = response.json()
                queue_running = data.get('queue_running', [])
                if queue_running:
                    for item in queue_running:
                        prompt_id = item.get('prompt_id')
                        if prompt_id:
                            self.current_generation = prompt_id
                            return self.parse_progress_from_queue(item)
                else:
                    self.current_generation = None
        except Exception:
            pass
        return None
    
    def parse_progress_from_queue(self, item):
        """Parse progress information from queue item"""
        data = item.get('data', {})
        extra_data = data.get('extra_data', {})
        
        if 'steps' in extra_data:
            steps = extra_data['steps']
            if 'start_step' in extra_data:
                start_step = extra_data['start_step']
                current_step = start_step
            else:
                current_step = 0
            return {
                'steps': steps,
                'current_step': current_step,
                'prompt_id': item.get('prompt_id')
            }
        return None
    
    def log_progress(self):
        """Log current progress if generation is active"""
        progress = self.get_progress_state()
        
        if progress and self.current_generation:
            steps = progress.get('steps', 0)
            current = progress.get('current_step', 0)
            prompt_id = progress.get('prompt_id')
            
            if steps > 0:
                current_key = f"{prompt_id}_current"
                last_step = self.last_step.get(current_key, 0)
                
                if current != last_step:
                    log_message(f"Generation step: {current}/{steps}")
                    self.last_step[current_key] = current
                
                current_time = time.time()
                last_log = self.last_log_time.get(current_key, 0)
                
                if current_time - last_log >= PROGRESS_LOG_INTERVAL:
                    log_message(f"Progress update - Step {current}/{steps} (Prompt: {prompt_id})")
                    self.last_log_time[current_key] = current_time
    
    def log_step_completion(self, step, max_steps):
        """Log step completion"""
        log_message(f"Node step completed: {step}/{max_steps}")

progress_tracker = ProgressTracker()

def monitor_thread():
    """Main monitoring loop"""
    log_message("Progress monitor started")
    
    queue_last_check = 0
    memory_last_check = 0
    progress_last_check = 0
    
    while True:
        current_time = time.time()
        
        if current_time - queue_last_check >= QUEUE_POLL_INTERVAL:
            log_queue_status()
            queue_last_check = current_time
        
        if current_time - memory_last_check >= VRAM_POLL_INTERVAL:
            check_memory_thresholds()
            memory_last_check = current_time
        
        if current_time - progress_last_check >= PROGRESS_LOG_INTERVAL:
            progress_tracker.log_progress()
            progress_last_check = current_time
        
        time.sleep(1)

def main():
    """Main entry point"""
    log_message("Starting ComfyUI Progress Monitor")
    
    monitor = threading.Thread(target=monitor_thread, daemon=True)
    monitor.start()
    
    log_message("Monitor thread started")
    
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        log_message("Progress monitor stopped")

if __name__ == "__main__":
    main()
