from pathlib import Path
import os 

folder = Path(__file__).resolve()
for file in os.listdir(path = folder):

    print(file)