from datetime import datetime

RED    = "\033[31m"
GREEN  = "\033[32m"
YELLOW = "\033[33m"
BLUE   = "\033[34m"
CYAN   = "\033[36m"
WHITE  = "\033[37m"
RESET  = "\033[0m"

warn_file = None
last_schedule = False
schedule_len = 0

def display_len(s: str):
    length = 0
    for c in s:
        if ord(c) > 127:
            length += 2
        else:
            length += 1
    return length

def handle_schedule():
    global last_schedule
    if last_schedule:
        print("")
        last_schedule = False

def report_error(message: str):
    handle_schedule()
    print(f"{RED}✖️ {message}{RESET}")
    exit(1)

def report_success(message: str):
    handle_schedule()
    print(f"{GREEN}✅ {message}{RESET}")

def report_process(message: str, end: str='\n'):
    handle_schedule()
    print(f"{CYAN}⏳ {message}{RESET}", end=end)

def report_warning(message: str):
    global warn_file
    if warn_file is None:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        warn_file = f"warnings_{timestamp}.log"
        with open(warn_file, "w", encoding="utf-8") as f:
            pass
    
    handle_schedule()
    print(f"{YELLOW}⚠️ {message}{RESET}")
    with open(warn_file, "a", encoding="utf-8") as f:
        f.write(f"{datetime.now().strftime('%Y-%m-%d %H:%M:%S')} - ⚠️ {message}\n")
    
def report_schedule(message: str):
    global last_schedule, schedule_len
    if last_schedule:
        print("\r" + " " * schedule_len, end="")

    last_schedule = True
    print(f"\r{BLUE}{message}{RESET}", end="")
    schedule_len = display_len(message)