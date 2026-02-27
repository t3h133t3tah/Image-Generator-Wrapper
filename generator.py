# Generator API for ComfyUI
import requests
import time
import os
import sys
import json
import shutil
from pathlib import Path
from tqdm import tqdm


class ImageGenerator:
    def __init__(self, host="127.0.0.1", port=8188):
        self.host = host
        self.port = port
        self.base_url = f"http://{host}:{port}"
        self.log_file = "generation_logs.txt"
    
    def _log_error(self, message):
        """Log errors to file"""
        timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
        with open(self.log_file, 'a') as f:
            f.write(f"[{timestamp}] {message}\n")
    
    def _post_prompt(self, workflow):
        """Submit workflow to ComfyUI"""
        try:
            response = requests.post(
                f"{self.base_url}/prompt",
                json={"prompt": workflow},
                timeout=10
            )
            response.raise_for_status()
            data = response.json()
            return data.get("prompt_id")
        except Exception as e:
            self._log_error(f"POST /prompt failed: {e}")
            raise
    
    def _get_queue_info(self):
        """Get queue information"""
        try:
            response = requests.get(f"{self.base_url}/queue", timeout=5)
            response.raise_for_status()
            return response.json()
        except Exception as e:
            self._log_error(f"GET /queue failed: {e}")
            return None
    
    def _get_history(self, prompt_id):
        """Get generation history for prompt_id"""
        try:
            response = requests.get(f"{self.base_url}/history/{prompt_id}", timeout=5)
            response.raise_for_status()
            return response.json()
        except Exception as e:
            self._log_error(f"GET /history/{prompt_id} failed: {e}")
            return None
    
    def _get_output_files(self, prompt_id):
        """Get output files from history"""
        history = self._get_history(prompt_id)
        if not history or prompt_id not in history:
            return []
        
        outputs = history[prompt_id].get("outputs", {})
        image_files = []
        
        for node_id, node_output in outputs.items():
            images = node_output.get("images", [])
            for img in images:
                filename = img.get("filename")
                subfolder = img.get("subfolder", "")
                type_ = img.get("type", "output")
                
                if filename:
                    image_files.append({"filename": filename, "subfolder": subfolder, "type": type_})
        
        return image_files
    
    def _poll_generation(self, prompt_id, progress_callback=None, timeout=300):
        """Poll for generation completion with progress"""
        import os
        
        start_time = time.time()
        last_steps = 0
        
        # Get total steps from workflow
        total_steps = 30  # Default
        workflow_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "outputs", "last_workflow.json")
        if os.path.exists(workflow_path):
            try:
                with open(workflow_path, 'r') as f:
                    workflow = json.load(f)
                    for node in workflow.values():
                        if node.get("class_type") == "KSampler":
                            total_steps = node.get("inputs", {}).get("steps", 30)
                            break
            except:
                pass
        
        while time.time() - start_time < timeout:
            queue_info = self._get_queue_info()
            
            if queue_info:
                queue_pending = queue_info.get("queue_pending", [])
                queue_running = queue_info.get("queue_running", [])
                
                # Check if our prompt is pending or running
                prompt_ids_pending = [item[1] for item in queue_pending]
                prompt_ids_running = [item[1] for item in queue_running]
                
                if prompt_id in prompt_ids_pending:
                    # Pending
                    progress = 0
                    if progress_callback:
                        progress_callback(progress, 0, 0)
                    
                elif prompt_id in prompt_ids_running:
                    # Running - estimate progress based on time
                    elapsed = time.time() - start_time
                    # Estimate ~2 seconds per step
                    estimated_total_time = total_steps * 2
                    progress = min(100, int((elapsed / estimated_total_time) * 100))
                    current_step = min(total_steps, int(elapsed / 2))
                    
                    if progress_callback:
                        progress_callback(progress, elapsed, current_step)
                
                else:
                    # Not in queue, should be in history
                    history = self._get_history(prompt_id)
                    if history and prompt_id in history:
                        # Check for images
                        files = self._get_output_files(prompt_id)
                        if files:
                            return files
                    else:
                        # Generation failed or complete
                        self._log_error(f"Prompt {prompt_id} not found in queue or history")
                        return None
            
            time.sleep(1)
        
        self._log_error(f"Generation timeout for prompt {prompt_id}")
        return None
    
    def generate_image(self, workflow, output_path, progress_callback=None, 
                       retries=3, timeout=300):
        """Generate image from workflow"""
        prompt_id = None
        
        for attempt in range(retries):
            try:
                # Submit workflow
                prompt_id = self._post_prompt(workflow)
                if not prompt_id:
                    raise ValueError("Failed to get prompt_id from server")
                
                print(f"[Generator] Submitted workflow, prompt_id: {prompt_id}")
                
                # Poll for completion
                files = self._poll_generation(prompt_id, progress_callback, timeout)
                
                if files:
                    # Find the first image file
                    for img in files:
                        filename = img.get("filename")
                        subfolder = img.get("subfolder", "")
                        type_ = img.get("type", "output")
                        
                        if filename:
                            full_path = os.path.join("S:/model_outputs/image_generator_outputs", subfolder, filename) if subfolder else os.path.join("S:/model_outputs/image_generator_outputs", filename)
                            if os.path.exists(full_path):
                                shutil.copy2(full_path, output_path)
                                print(f"[Generator] Image saved to: {output_path}")
                                return output_path
                            
                    # If we found files but none match, return first
                    if files:
                        first_file = files[0]
                        filename = first_file.get("filename")
                        subfolder = first_file.get("subfolder", "")
                        if subfolder:
                            return os.path.join("S:/model_outputs/image_generator_outputs", subfolder, filename)
                        else:
                            return os.path.join("S:/model_outputs/image_generator_outputs", filename)
                
            except Exception as e:
                self._log_error(f"Generation attempt {attempt + 1} failed: {e}")
                print(f"[Generator] Attempt {attempt + 1}/{retries} failed: {e}")
                
                if attempt < retries - 1:
                    print("[Generator] Retrying...")
                    time.sleep(2)
                else:
                    raise
        
        self._log_error(f"All {retries} attempts failed for workflow")
        raise RuntimeError(f"All {retries} attempts failed")
    
    def generate_from_workflow(self, workflow_json, output_path, **kwargs):
        """Generate image from workflow JSON"""
        import json
        workflow = json.loads(workflow_json) if isinstance(workflow_json, str) else workflow_json
        return self.generate_image(workflow, output_path, **kwargs)


# Progress callback examples
def progress_callback(steps_completed, total_steps, current_step):
    """Example progress callback with progress bar"""
    if total_steps and total_steps > 0:
        progress = int((current_step / total_steps) * 100)
        bar_length = 40
        filled = int(bar_length * current_step / total_steps)
        bar = '#' * filled + '-' * (bar_length - filled)
        eta = int((total_steps - current_step) * 2)  # Estimate 2 seconds per step
        print(f"\r|{bar}| {progress}% - Step {current_step}/{total_steps} - ETA: {eta}s", end='')
