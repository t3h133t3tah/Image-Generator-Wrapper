# SDXL Image Generator CLI
import argparse
import os
import sys
import json
import shutil
from datetime import datetime
from pathlib import Path

# Add current directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from comfy_runner import ComfyUIRunner
from workflow_builder import build_sdxl_workflow
from generator import ImageGenerator


def get_default_output_dir():
    """Get default output directory"""
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "outputs")


def parse_args():
    """Parse command line arguments"""
    parser = argparse.ArgumentParser(
        description="SDXL Image Generator via ComfyUI",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py --prompt "a futuristic city at sunset"
  python main.py --prompt "portrait of woman" --width 768 --height 1024
  python main.py -p "cyberpunk street" --steps 40 --cfg 7.5 --seed 42
        """
    )
    
    parser.add_argument("-p", "--prompt", required=True,
                        help="Positive prompt for image generation")
    parser.add_argument("-n", "--negative-prompt", default="",
                        help="Negative prompt (optional)")
    parser.add_argument("-w", "--width", type=int, default=1024,
                        help="Image width (default: 1024)")
    parser.add_argument("-H", "--height", type=int, default=1024,
                        help="Image height (default: 1024)")
    parser.add_argument("-s", "--steps", type=int, default=40,
                        help="Number of inference steps (default: 40 for better quality)")
    parser.add_argument("-c", "--cfg", type=float, default=7.5,
                        help="CFG scale (default: 7.5)")
    parser.add_argument("-S", "--seed", type=int, default=42,
                        help="Random seed (default: 42)")
    parser.add_argument("--scheduler", default="karras",
                        choices=["simple", "sgm_uniform", "karras", "exponential", 
                                "ddim_uniform", "beta", "normal", "linear_quadratic", "kl_optimal"],
                        help="Scheduler algorithm (default: karras)")
    parser.add_argument("--denoise", type=float, default=1.0,
                        help="Denoise strength for refiner (default: 0.3)")
    parser.add_argument("-o", "--output", 
                        help="Output file path (default: outputs/uuid.png)")
    parser.add_argument("--host", default="127.0.0.1",
                        help="ComfyUI host (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8188,
                        help="ComfyUI port (default: 8188)")
    parser.add_argument("--comfy-dir", 
                        help="ComfyUI directory (auto-detected if not specified)")
    
    return parser.parse_args()


def validate_resolution(width, height):
    """Validate and report resolution info"""
    mp = (width * height) / 1_000_000
    print(f"[Resolution] {width}x{height} = {mp:.2f} MP")
    
    # SDXL optimal: ~1MP
    if 0.8 <= mp <= 1.2:
        print("[Resolution] Optimal for SDXL (target ~1MP)")
    elif mp < 0.5:
        print("[Resolution] Warning: Low resolution (<0.5MP)")
    elif mp > 2.0:
        print("[Resolution] Warning: High resolution (>2MP)")
    
    return width, height


def progress_callback(progress, elapsed_seconds, current_step):
    """Progress callback with ETA"""
    if progress > 0:
        # Estimate total time
        total_estimate = elapsed_seconds / (progress / 100) if progress > 0 else 0
        eta = max(0, int(total_estimate - elapsed_seconds))
        
        bar_length = 40
        filled = int(bar_length * progress / 100)
        bar = '#' * filled + '-' * (bar_length - filled)
        
        print(f"\r|{bar}| {progress}% - Step {current_step} - Elapsed: {elapsed_seconds}s - ETA: {eta}s", end='')
        sys.stdout.flush()


def main():
    args = parse_args()
    
    # Validate resolution
    width, height = validate_resolution(args.width, args.height)
    
    # Generate output filename if not specified
    if not args.output:
        os.makedirs("outputs", exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        args.output = os.path.join("outputs", f"sdxl_{timestamp}_{args.seed}.png")
    
    print(f"[Generator] Output: {args.output}")
    print(f"[Generator] Prompt: {args.prompt}")
    if args.negative_prompt:
        print(f"[Generator] Negative: {args.negative_prompt}")
    print(f"[Generator] Steps: {args.steps}, CFG: {args.cfg}, Scheduler: {args.scheduler}")
    print(f"[Generator] Seed: {args.seed}")
    
    # Build workflow
    print("\n[Workflow] Building workflow...")
    workflow_builder = build_sdxl_workflow(
        prompt=args.prompt,
        negative_prompt=args.negative_prompt,
        width=width,
        height=height,
        steps=args.steps,
        cfg=args.cfg,
        seed=args.seed,
        scheduler=args.scheduler,
        output_dir=args.output
    )
    workflow = workflow_builder.workflow
    
    # Save workflow for reference
    workflow_path = args.output.replace('.png', '.json')
    workflow_builder.save(workflow_path)
    print(f"[Workflow] Saved to: {workflow_path}")
    
    # Start ComfyUI server
    print("\n[ComfyUI] Starting server...")
    with ComfyUIRunner(host=args.host, port=args.port, comfy_dir=args.comfy_dir) as runner:
        # Create generator
        generator = ImageGenerator(host=args.host, port=args.port)
        
        print("\n[Generator] Starting generation...")
        start_time = datetime.now()
        
        try:
            # Generate image
            result = generator.generate_image(
                workflow=workflow,
                output_path=args.output,
                progress_callback=progress_callback,
                retries=3
            )
            
            # Save workflow path for progress callback
            workflow_path = os.path.join(get_default_output_dir(), "last_workflow.json")
            if os.path.exists(workflow_path):
                shutil.copy2(workflow_path, args.output.replace('.png', '_workflow.json'))
            
            # Calculate duration
            elapsed = (datetime.now() - start_time).total_seconds()
            
            print(f"\n[Generator] Complete!")
            print(f"[Generator] Duration: {elapsed:.1f} seconds")
            print(f"[Generator] Output: {result}")
            
        except Exception as e:
            print(f"\n[Generator] Failed: {e}")
            raise


if __name__ == "__main__":
    main()
