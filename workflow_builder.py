import json
import uuid
import os


class WorkflowBuilder:
    def __init__(self):
        self.workflow = {}
        self.node_id = 1
    
    def add_node(self, class_type, inputs, node_id=None):
        """Add a node to the workflow"""
        if node_id is None:
            node_id = self.node_id
            self.node_id += 1
        
        self.workflow[node_id] = {
            "class_type": class_type,
            "inputs": inputs
        }
        return node_id
    
    def build_sdxl_workflow(self, prompt, negative_prompt, width, height, 
                            steps, cfg, seed, scheduler, output_dir):
        """Build SDXL workflow with base + refiner pipeline for best quality"""
        self.workflow = {}
        self.node_id = 1
        
        base_model = r"S:\models\sdxl\sd_xl_base_1.0.safetensors"
        refiner_model = r"S:\models\sdxl\sd_xl_refiner_1.0.safetensors"
        
        # Node 1: Load Base Checkpoint
        node_base = self.add_node("CheckpointLoaderSimple", {
            "ckpt_name": base_model
        })
        
        # Node 2: Load Refiner Checkpoint  
        node_refiner = self.add_node("CheckpointLoaderSimple", {
            "ckpt_name": refiner_model
        })
        
        # Node 3: Empty Latent Image
        width, height = self._adjust_resolution(width, height)
        node_latent = self.add_node("EmptyLatentImage", {
            "width": width,
            "height": height,
            "batch_size": 1
        })
        
        # Node 4: CLIP Text Encode (positive prompt)
        node_positive = self.add_node("CLIPTextEncode", {
            "clip": [str(node_base), 1],
            "text": prompt
        })
        
        # Node 5: CLIP Text Encode (negative prompt)
        node_negative = self.add_node("CLIPTextEncode", {
            "clip": [str(node_base), 1],
            "text": negative_prompt
        })
        
        # Node 6: Base KSampler (high quality sampler, full denoising)
        node_sampler_base = self.add_node("KSampler", {
            "model": [str(node_base), 0],
            "seed": seed,
            "steps": steps,
            "cfg": cfg,
            "sampler_name": "dpmpp_2m",
            "scheduler": scheduler,
            "positive": [str(node_positive), 0],
            "negative": [str(node_negative), 0],
            "latent_image": [str(node_latent), 0],
            "denoise": 1.0
        })
        
        # Node 7: CLIP Text Encode (positive prompt, using refiner CLIP)
        node_positive_refiner = self.add_node("CLIPTextEncode", {
            "clip": [str(node_refiner), 1],
            "text": prompt
        })
        
        # Node 8: CLIP Text Encode (negative prompt, using refiner CLIP)
        node_negative_refiner = self.add_node("CLIPTextEncode", {
            "clip": [str(node_refiner), 1],
            "text": negative_prompt
        })
        
        # Node 9: Refiner KSampler (runs 20 refinement steps for final details)
        node_sampler_refiner = self.add_node("KSampler", {
            "model": [str(node_refiner), 0],
            "seed": seed,
            "steps": steps,
            "cfg": cfg,
            "sampler_name": "dpmpp_2m",
            "scheduler": scheduler,
            "positive": [str(node_positive_refiner), 0],
            "negative": [str(node_negative_refiner), 0],
            "latent_image": [str(node_sampler_base), 0],
            "denoise": 1.0
        })
        
        # Node 10: VAE Decode (from refiner)
        node_vae = self.add_node("VAEDecode", {
            "samples": [str(node_sampler_refiner), 0],
            "vae": [str(node_refiner), 2]
        })
        
        # Node 11: Save Image
        os.makedirs(output_dir, exist_ok=True)
        node_save = self.add_node("SaveImage", {
            "images": [str(node_vae), 0],
            "filename_prefix": "sdxl_quality"
        })
        
        return self.workflow
    
    def _adjust_resolution(self, width, height):
        """Adjust resolution to be valid and target ~1MP for SDXL"""
        target_mp = 1.0
        current_mp = (width * height) / 1_000_000
        
        width = max(64, width)
        height = max(64, height)
        width = (width // 8) * 8
        height = (height // 8) * 8
        
        if current_mp < 0.5:
            scale = (target_mp / current_mp) ** 0.5
            width = int(width * scale)
            height = int(height * scale)
        elif current_mp > 2.0:
            scale = (target_mp / current_mp) ** 0.5
            width = int(width * scale)
            height = int(height * scale)
        
        width = max(64, min(4096, (width // 8) * 8))
        height = max(64, min(4096, (height // 8) * 8))
        
        return width, height
    
    def to_json(self):
        """Export workflow to JSON string"""
        return json.dumps(self.workflow, indent=2)
    
    def save(self, filepath):
        """Save workflow to JSON file"""
        with open(filepath, 'w') as f:
            json.dump(self.workflow, f, indent=2)


def build_sdxl_workflow(prompt, negative_prompt, width, height, 
                        steps, cfg, seed, scheduler, output_dir):
    """Convenience function to build and return workflow"""
    builder = WorkflowBuilder()
    workflow = builder.build_sdxl_workflow(
        prompt, negative_prompt, width, height, steps, cfg, seed, 
        scheduler, output_dir
    )
    return builder
