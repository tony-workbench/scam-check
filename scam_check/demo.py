"""Print the recorded real run in the terminal. No key, no network."""


def show(run):
    print(f"Scam Check: replay of one real run (a user agent, Scam Check and Agent Memory over Fetch.ai, "
          f"ASI:One {run['model']} reading each message)\n")
    for step in run["steps"]:
        print(f"  {run['user']} -> Scam Check: \"{step['user_says']}\"")
        if step.get("memory"):
            told = "; ".join(f"{k}: {', '.join(v)}" for k, v in step["memory"].items() if v) or "nothing yet"
            print(f"      Scam Check read from Agent Memory: {told}")
        for line in step["reply"].splitlines():
            print(f"      {line}")
        print()
