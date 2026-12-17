from experiment import batch
from validate_link import CHECK, FOCUS, OUT

if __name__ == "__main__":
    batch(FOCUS, CHECK, ["LINK23", "LINK47"], "ablation", output=OUT, extended=True)
