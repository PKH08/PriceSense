"""Run ETL -> forecast -> expert system. Add --simulate to deliver the next day's file first."""
import logging, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).parent

def main():
    logging.basicConfig(filename=ROOT / "pipeline.log", level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    steps = [["etl.py"], ["forecast.py"], ["expert.py"]]
    if "--simulate" in sys.argv:
        steps.insert(0, ["phase1_data_setup.py", "release"])
    for step in steps:
        result = subprocess.run([sys.executable, str(ROOT / step[0]), *step[1:]], capture_output=True, text=True)
        if result.returncode:
            logging.error("%s failed: %s", step[0], result.stderr.strip())
            print(f"{step[0]} failed. See pipeline.log")
            sys.exit(1)
        logging.info("%s ok: %s", step[0], result.stdout.strip().splitlines()[-1:])
    print("Pipeline finished")

if __name__ == "__main__":
    main()
