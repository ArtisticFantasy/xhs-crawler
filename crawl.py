from report import *
from response import ResponseListener
import asyncio
from datetime import datetime
import random

def parse_create_time(create_time: int):
    return datetime.fromtimestamp(create_time / 1000).strftime("%Y-%m-%d %H:%M:%S")

async def crawl_main_content(page):
    # 貌似抓不到json文件？只能从html读取
    detail_title = page.locator('#detail-title').first
    detail_desc = page.locator('#detail-desc .note-text').first
    detail_date = page.locator('.bottom-container .date').first

    try:
        await detail_date.wait_for(state='attached', timeout=5000)
    except Exception as e:
        return None
    
    title = await detail_title.inner_text() if await detail_title.count() > 0 else ''
    content = await detail_desc.inner_text() if await detail_desc.count() > 0 else ''
    date = await detail_date.inner_text() if await detail_date.count() > 0 else ''

    return {
        "title": title,
        "content": content,
        "date": date
    }

def parse_one_sub_comment(sub_comment, parent_id, is_sub=True):
    try:
        id = sub_comment['id']
        content = sub_comment['content']
        user_id = sub_comment['user_info']['user_id']
        user_name = sub_comment['user_info']['nickname']
        time = parse_create_time(sub_comment['create_time'])
        like_count = int(sub_comment['like_count'])

        image_urls = []
        for image in sub_comment.get('pictures', []):
            image_urls.append(image['url_default'])
        
        if is_sub:
            if sub_comment['target_comment']['id'] != parent_id:
                content = "回复" + sub_comment['target_comment']['user_info']['nickname'] + " : " + content
        
        return {
            "id": id,
            "user_id": user_id,
            "user_name": user_name,
            "time": time,
            "content": content,
            "image_urls": image_urls,
            "like_count": like_count
        }

    except Exception as e:
        return None

class SubCommentsListener(ResponseListener):
    def __init__(self, page, parent_comment_id):
        super().__init__(page)
        self.parent_comment_id = parent_comment_id
        self.sub_comments = []
        self.new_item = asyncio.Event()
        self.has_more = True
    
    async def get_results(self):
        return self.sub_comments

    async def on_response(self, response):
        if "comment/sub/page?note_id=" not in response.url:
            return
        if f"root_comment_id={self.parent_comment_id}" not in response.url:
            return
              
        data = await response.json()

        self.has_more = data.get('data', {}).get('has_more', False)
        self.new_item.set()

        for comment in data['data']['comments']:
            parsed_sub_comment = parse_one_sub_comment(comment, self.parent_comment_id)
            if parsed_sub_comment is not None:
                self.sub_comments.append(parsed_sub_comment)

class CommentsListener(ResponseListener):
    def __init__(self, page, note_id, note_url):
        super().__init__(page)
        self.comments = []
        self.note_id = note_id
        self.note_url = note_url
    
    async def get_results(self):
        return self.comments
    
    async def on_response(self, response):
        if not f"comment/page?note_id={self.note_id}" in response.url:
            return
        
        # 排除sub comment
        if "&root_comment_id=" in response.url:
            return
        
        data = await response.json()

        if not data.get('data', {}).get('has_more', False):
            self.stop_event.set()

        for comment in data['data']['comments']:
            cur_comment = parse_one_sub_comment(comment, self.note_id, False)
            if not cur_comment:
                continue

            cur_comment['sub_comments'] = []

            id = comment['id']

            comment_ele = self.page.locator(f'#comment-{id}')
            cnt = 0
            while await comment_ele.count() == 0:
                cnt += 1
                try:
                    await self.page.locator('.note-scroller').first.hover()
                    await self.page.mouse.wheel(0, random.randint(100, 300))
                except Exception as e:
                    pass

                await asyncio.sleep(random.uniform(0.3, 0.7))

                if cnt >= 10:
                    break
            
            if await comment_ele.count() == 0:
                report_warning(f"笔记 {self.note_id} 的部分评论可能未能加载，请手动访问 {self.note_url} 查看")
                return
            
            try:
                await comment_ele.scroll_into_view_if_needed()
                await asyncio.sleep(random.uniform(0.3, 0.7))
            except Exception as e:
                pass

            for sub_comment in comment.get('sub_comments', []):
                parsed_sub_comment = parse_one_sub_comment(sub_comment, id)
                if parsed_sub_comment is not None:
                    cur_comment['sub_comments'].append(parsed_sub_comment)
            
            parent = comment_ele.locator('..')

            if comment.get('sub_comment_has_more', False):
                has_more = True
                
                sub_listener = SubCommentsListener(self.page, id)
                await sub_listener.start()
                await asyncio.sleep(1)
                while has_more:
                    try:
                        await parent.locator('.reply-container .show-more').first.wait_for(state='attached', timeout=5000)
                    except Exception as e:
                        report_warning(f"笔记 {self.note_id} 的部分子评论可能未能加载，请手动访问 {self.note_url} 查看")
                        break
                    
                    sub_listener.new_item.clear()
                    try:
                        await parent.locator('.reply-container .show-more').first.scroll_into_view_if_needed()
                        await asyncio.sleep(0.5)
                        await parent.locator('.reply-container .show-more').first.click()
                        #await sub_listener.new_item.wait()
                        try:
                            await asyncio.wait_for(sub_listener.new_item.wait(), timeout=10)
                        except Exception as e:
                            report_warning(f"笔记 {self.note_id} 的部分子评论可能未能加载，请手动访问 {self.note_url} 查看")
                            break
                    except Exception as e:
                        pass
                    
                    await asyncio.sleep(0.5)
                    has_more = sub_listener.has_more
                
                cur_comment['sub_comments'].extend(await sub_listener.stop())
            
            self.comments.append(cur_comment)

async def crawl_one(context, note):
    page = await context.new_page()
    note_url = f"https://www.xiaohongshu.com/explore/{note['id']}?xsec_token={note['xsec_token']}"
    listener = CommentsListener(page, note['id'], note_url)
    await listener.start()
    await asyncio.sleep(1)

    await page.goto(note_url)
    await page.wait_for_load_state()

    '''
    主内容抓取
    从HTML抓取内容
    '''
    result = await crawl_main_content(page)
    await asyncio.sleep(1)

    if result is None:
        report_warning(f"笔记 {note['id']} 主要内容抓取失败，请手动访问 {note_url} 查看")
        await listener.stop()
        await page.close()
        return None
    
    '''
    评论抓取
    这块逻辑比较复杂。小红书服务端会返回评论相关的json文件。评论采用楼中楼模式，最高两层。
    对于父评论而言，向下滚动即可拉取新的json。
    对于子评论而言，数量很多时，需要在父评论楼层最后的网页处主动点击“加载更多评论”，以拉取新的json。
    '''
    
    while not listener.stop_event.is_set():
        await listener.queue.join()
        
        try:
            await page.locator('.note-scroller').first.hover()
            await page.mouse.wheel(0, random.randint(300, 700))
            await asyncio.sleep(random.uniform(0.5, 1.5))
        except Exception as e:
            pass
    
    result['comments'] = await listener.stop()

    await page.close()
    
    note_detail = {
        "id": note['id'],
        "user_id": note['user_id'],
        "user_name": note['user_name'],
        "time": result['date'],
        "title": result['title'],
        "content": result['content'],
        "image_urls": note['image_urls'],
        "comments": result['comments'],
        "like_count": note['like_count'],
        "note_url": note_url
    }

    return note_detail
    