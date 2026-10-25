import sys
import traceback

if __name__ == "__main__":
    try:
        from ml.train import run_full_training_and_comparison
        print("[*] Starting run_full_training_and_comparison()...", flush=True)
        run_full_training_and_comparison()
        print("[+] Training completed successfully!", flush=True)
    except Exception as e:
        traceback.print_exc()
        sys.exit(1)
