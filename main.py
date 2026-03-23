from playwright.async_api import async_playwright
import asyncio
from login import login
from search import search
from crawl import crawl_one
from report import *
import json, sys

USER_DATA_DIR = "./browser_profile"

def get_user_agent():
    if sys.platform == "darwin":
        return "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    elif sys.platform == "win32":
        return "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    else:
        return "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"

async def main():
    async with async_playwright() as p:
        context = await p.chromium.launch_persistent_context(
            user_data_dir=USER_DATA_DIR,
            headless=True,
            user_agent=get_user_agent()
        )
        await login(context)
        
        keyword = input("请输入搜索关键词: ")
        pages = int(input("请输入要爬取的页数（每页20条左右）: "))
        notes = await search(context, keyword, pages)

        if len(notes) == 0:
            report_warning("未找到相关笔记，退出程序...")
            await context.close()
            return

        cont = input("是否开始爬取？(y/N): ")
        if cont.lower() != 'y':
            report_process("已取消爬取，正在退出...")
            await context.close()
            return
        
        results_file = f"results_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{keyword}_{pages}_pages.jsonl"
        with open(results_file, "w", encoding="utf-8") as f:
            pass

        report_process(f"开始爬取，结果将保存至 {results_file} ...")

        last_output_len = 0

        for i, note in enumerate(notes):
            msg = f"[{i+1}/{len(notes)}] 正在爬取笔记: {note['id']}" + (f" - {note['title']}" if note['title'] != '' else '')
            report_schedule(msg)
            note_detail = await crawl_one(context, note)
            with open(results_file, "a", encoding="utf-8") as f:
                f.write(json.dumps(note_detail, ensure_ascii=False, indent = 4) + "\n")
             
        report_success(f"爬取完成，退出程序...")
        await context.close()

if __name__ == "__main__":
    asyncio.run(main())
