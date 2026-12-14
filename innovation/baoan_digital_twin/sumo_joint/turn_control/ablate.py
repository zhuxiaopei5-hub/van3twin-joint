from experiment import FOCUS, batch

if __name__ == "__main__":
    batch(FOCUS, list(range(161, 166)), ["BRAKE", "SEPARATE"], "ablation")
