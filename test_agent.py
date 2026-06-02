from agent import run_agent

answer, tools_used, history = run_agent("What happened to activation rates recently?")

print("Tools used:")
for tool in tools_used:
    print(f"  {tool['tool']}({tool['input']})")

print(f"\nAnswer: {answer}")