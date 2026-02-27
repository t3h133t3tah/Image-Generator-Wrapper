# ComfyUI headless server management
import subprocess
import time
import sys
import os
import logging
import threading
from datetime import datetime


def setup_logging(log_file=None):
    """Configure logging for ComfyUI runner"""
    if log_file is None:
        log_file = os.path.join(
            os.path.dirname(os.path.abspath(__file__)),
            "comfyui_startup.log"
        )
    
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s [%(levelname)s] %(message)s',
        handlers=[
            logging.FileHandler(log_file, mode='a'),
            logging.StreamHandler(sys.stdout)
        ]
    )
    return logging.getLogger(__name__)


class ComfyUIRunner:
    def __init__(self, host="127.0.0.1", port=8188, comfy_dir=None, log_file=None):
        self.host = host
        self.port = port
        self.process = None
        self.comfy_dir = comfy_dir or self._find_comfyui()
        self.log_file = log_file
        self.logger = setup_logging(log_file)
        self._output_thread = None
        self._stop_output = threading.Event()
    
    def _find_comfyui(self):
        """Find ComfyUI installation in current directory or parent"""
        current = os.path.dirname(os.path.abspath(__file__))
        while current != os.path.dirname(current):
            candidate = os.path.join(current, "ComfyUI")
            if os.path.isdir(candidate):
                return candidate
            current = os.path.dirname(current)
        return None
    
    def _stream_output(self, stream, prefix):
        """Stream output from a process pipe in real-time"""
        for line in iter(stream.readline, ''):
            if self._stop_output.is_set():
                break
            if line:
                line = line.rstrip()
                self.logger.info(f"{prefix}: {line}")
    
    def start(self):
        """Start ComfyUI server in background"""
        if not self.comfy_dir:
            raise RuntimeError("ComfyUI not found. Please install it first.")
        
        self.logger.info(f"Starting ComfyUI server from: {self.comfy_dir}")
        self.logger.info(f"Server will listen on {self.host}:{self.port}")
        
        python_exe = sys.executable
        main_script = os.path.join(self.comfy_dir, "main.py")
        cmd = [
            python_exe, main_script,
            "--listen", self.host,
            "--port", str(self.port)
        ]
        
        self.logger.info(f"Command: {' '.join(cmd)}")
        
        self.process = subprocess.Popen(
            cmd,
            cwd=self.comfy_dir,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1
        )
        
        self._stop_output.clear()
        self._output_thread = threading.Thread(
            target=self._stream_output,
            args=(self.process.stdout, "ComfyUI"),
            daemon=True
        )
        self._output_thread.start()
        
        self.logger.info("Waiting for server to start...")
        
        if self._wait_for_server():
            self.logger.info(f"Server started successfully on http://{self.host}:{self.port}")
            return True
        else:
            self.logger.error("Server failed to start within timeout")
            self.stop()
            return False
    
    def _wait_for_server(self, timeout=120):
        """Wait for server to be ready"""
        import requests
        
        start_time = time.time()
        spinner = ['|', '/', '-', '\\']
        spinner_idx = 0
        
        while time.time() - start_time < timeout:
            try:
                response = requests.get(f"http://{self.host}:{self.port}", timeout=2)
                if response.status_code == 200:
                    elapsed = int(time.time() - start_time)
                    self.logger.info(f"Server ready after {elapsed}s")
                    return True
            except requests.exceptions.RequestException:
                pass
            
            if self.process and self.process.poll() is not None:
                self.logger.error("Server process crashed during startup")
                return False
            
            elapsed = int(time.time() - start_time)
            sys.stdout.write(f"\r[{spinner[spinner_idx]}] Waiting for ComfyUI... {elapsed}s")
            sys.stdout.flush()
            spinner_idx = (spinner_idx + 1) % len(spinner)
            time.sleep(0.5)
        
        sys.stdout.write("\n")
        return False
    
    def stop(self):
        """Stop ComfyUI server"""
        if self.process:
            self.logger.info("Shutting down ComfyUI server...")
            self._stop_output.set()
            self.process.terminate()
            try:
                self.process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.logger.warning("Server did not stop gracefully, forcing kill")
                self.process.kill()
            self.process = None
            self.logger.info("Server stopped")
    
    def __enter__(self):
        self.start()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.stop()
        return False
