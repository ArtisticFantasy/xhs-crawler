from report import *
from response import ResponseListener
import json, re, asyncio
import random

XHS_SEARCH_URL = "https://www.xiaohongshu.com/search_result?keyword="

class NotesListener(ResponseListener):
    def __init__(self, page, pages):
        super().__init__(page)
        self.pages = pages
        self.notes_list = []
        self.last_output_len = 0
    
    async def get_results(self):
        return self.notes_list

    async def on_response(self, response):
        if "search/notes" not in response.url:
            return
        
        request = response.request
        post_data = request.post_data
        has_time_descending = False
    
        if post_data:
            body = json.loads(post_data)
        
            filters = body.get("filters", [])
            has_time_descending = any(
                "time_descending" in filter.get("tags", [])
                for filter in filters
            )

            page_num = int(body.get("page", 0))
            if page_num > self.pages:
                self.stop_event.set()
                return
        
        if not has_time_descending:
            return

        try:
            data = await response.json()
            for item in data["data"]["items"]:
                if item["model_type"] != "note":
                    continue
                
                note_card = item.get("note_card", {})
                publish_time = ''

                for tag in note_card.get("corner_tag_info", []):
                    if tag.get("type", '') == "publish_time":
                        publish_time = tag.get("text", '')
                        break
                
                image_urls = []
                images = note_card.get("image_list", [])

                for image in images:
                    info_list = image.get("info_list", [])
                    for info in info_list:
                        if info.get('image_scene', '') == 'WB_DFT':
                            image_urls.append(info.get('url', ''))
                            break

                self.notes_list.append({
                    "id": item["id"],
                    "title": note_card.get('display_title', ''),
                    "user_id": note_card.get('user', {}).get('user_id', ''),
                    "user_name": note_card.get('user', {}).get('nick_name', ''),
                    "time": publish_time,
                    "xsec_token": item["xsec_token"],
                    "image_urls": image_urls,
                    "like_count": int(note_card.get('interact_info', {}).get('liked_count', 0))
                })

                msg = f"搜索笔记中（共{len(self.notes_list)}条）最新时间: {publish_time}..."
                report_schedule(msg)

        except Exception as e:
            pass

async def change_to_recent(page):
    try:
        filter_button = page.locator('.filter:has-text("筛选")').first
        await filter_button.wait_for(state="visible", timeout=5000)
        await filter_button.hover()
        recent_button = page.locator('.filters .tags', has_text=re.compile(r'^最新$')).first
        await recent_button.wait_for(state="visible", timeout=5000)
        await recent_button.click()
        await asyncio.sleep(1)
        return True
    except Exception as e:
        return False

async def search(context, keyword, pages=3):
    page = await context.new_page()
    await page.goto(XHS_SEARCH_URL + keyword)
    await page.wait_for_load_state()

    listener = NotesListener(page, pages)
    await listener.start()
    await asyncio.sleep(1)

    while True:
        if await change_to_recent(page):
            break

        report_warning("未找到最新排序选项，正在重试...")
        await asyncio.sleep(1)

    viewport = page.viewport_size

    while not listener.stop_event.is_set():
        try:
            await page.mouse.move(viewport["width"] / 2 * random.uniform(0.8, 1.2), viewport["height"] / 2 * random.uniform(0.8, 1.2))
            await page.mouse.wheel(0, random.randint(300, 700))
            await asyncio.sleep(random.uniform(0.5, 1.5))
        except Exception as e:
            pass

    notes = await listener.stop()
    
    report_success(f"搜索完成，共找到 {len(notes)} 条笔记")

    return notes