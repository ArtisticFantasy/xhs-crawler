from report import *
import re, asyncio
import base64
import sys, subprocess
import os

async def message_login(page):
    # 暂时弃用，需开启有头模式
    phonenumber_box = page.get_by_placeholder('输入手机号')
    verifcode_box = page.get_by_placeholder('输入验证码')
    verifcode_button = page.locator('.code-button:has-text("获取验证码")')
    login_button = page.locator('button.submit:has-text("登录")')
    agree_icon = page.locator('.agree-icon .icon-wrapper')
    me_span = page.locator('.channel', has_text=re.compile(r'^我$')).first
    box_found = False
    async def wait_login_box():
        await asyncio.gather(
            phonenumber_box.wait_for(state='attached', timeout=5000),
            verifcode_box.wait_for(state='attached', timeout=5000),
            verifcode_button.wait_for(state='attached', timeout=5000),
            login_button.wait_for(state='attached', timeout=5000),
            agree_icon.wait_for(state='attached', timeout=5000)
        )
        return "login_box"

    async def wait_me_span():
        await me_span.wait_for(state='attached', timeout=5000)
        return "me_span"

    try:
        done, pending = await asyncio.wait(
            [
                asyncio.create_task(wait_login_box()),
                asyncio.create_task(wait_me_span()),
            ],
            return_when=asyncio.FIRST_COMPLETED
        )

        for task in pending:
            task.cancel()
        
        result = done.pop().result()
        
        if result == "login_box":
            box_found = True
        
    except Exception as e:
        pass

    if box_found:
        phonenumber = input("请输入手机号: ")
        await phonenumber_box.fill(phonenumber)
        await agree_icon.click()
        await verifcode_button.click()
        verifcode = input("请输入验证码: ")
        await verifcode_box.fill(verifcode)
        await login_button.click()
        await page.wait_for_load_state("networkidle")

        await asyncio.get_event_loop().run_in_executor(None, input, "登录完成后按 Enter 继续...")

async def qr_code_login(page):
    async def wait_qr_code():
        await page.locator('.qrcode-img').wait_for(state='attached', timeout=5000)

        src = await page.locator('.qrcode-img').get_attribute('src')
        b64_data = src.split(',', 1)[1]
        img_data = base64.b64decode(b64_data)
        
        with open('qrcode.png', 'wb') as f:
            f.write(img_data)
        
        # 自动打开图片
        cmds = {
            'darwin': ['open', 'qrcode.png'],
            'win32':  ['start', 'qrcode.png'],
            'linux':  ['xdg-open', 'qrcode.png'],
        }
        cmd = cmds.get(sys.platform)
        if cmd:
            subprocess.Popen(cmd, shell=(sys.platform == 'win32'))

        report_process("二维码已打开，请用小红书APP扫码登录...")
        return "qr_code"

    async def wait_me_span():
        me_span = page.locator('.channel', has_text=re.compile(r'^我$')).first
        await me_span.wait_for(state='attached', timeout=5000)
        return "me_span"
    
    try:
        done, pending = await asyncio.wait(
            [
                asyncio.create_task(wait_qr_code()),
                asyncio.create_task(wait_me_span()),
            ],
            return_when=asyncio.FIRST_COMPLETED
        )

        for task in pending:
            task.cancel()
        
        result = done.pop().result()
        
        if result == "qr_code":
            await asyncio.get_event_loop().run_in_executor(None, input, "扫码完成后按 Enter 继续...")
            os.remove('qrcode.png')
            await page.wait_for_load_state()

    except Exception as e:
        pass
    


async def login(context):
    if context.pages:
        report_process("使用现有浏览器配置文件登录...")
        page = context.pages[0]
    else:
        page = await context.new_page()
    await page.goto("https://www.xiaohongshu.com/")
    await page.wait_for_load_state()

    await qr_code_login(page)

    me_span = page.locator('.channel', has_text=re.compile(r'^我$'))

    if await me_span.count() > 0:
        report_success("登录成功！")
    else:
        report_error("登录失败，请重试！")