# 小红书爬虫

## 依赖
基于playwright绕过小红书的反爬机制，建议在虚拟环境下安装如下配置：
```shell
pip3 install playwright
playwright install chromium
```

## 使用
运行main.py以启动程序，初次使用会提示进行扫码登录账号。
```shell
python3 main.py
```

之后指定搜索关键词和需要爬取的页数即可进行爬虫，结果会被保存在一个jsonl文件中。