# -*- coding: utf-8 -*-
import json
import base64
from pathlib import Path

GROUP_ID = "549457308456387"

def get_numeric_post_id(uzpf_id: str):
    try:
        s = uzpf_id
        pad = 4 - len(s) % 4
        if pad != 4:
            s += "=" * pad
        decoded = base64.b64decode(s).decode("utf-8", errors="ignore")
        parts = decoded.split(":")
        for p in reversed(parts):
            if p.isdigit() and len(p) >= 10:
                return p
    except:
        pass
    return None

# def process(input_file: str):
#     inp = Path(input_file)
#     out = inp.with_name(inp.stem + "_fixed.jsonl")
    
#     count = 0
#     with open(inp, "r", encoding="utf-8") as fin, open(out, "w", encoding="utf-8") as fout:
#         for line in fin:
#             line = line.strip()
#             if not line:
#                 continue
#             data = json.loads(line)
#             pid = data.get("post_id", "")
#             numeric = get_numeric_post_id(pid)
#             if numeric:
#                 data["numeric_post_id"] = numeric
#                 data["post_id"] = f"https://www.facebook.com/groups/{GROUP_ID}/posts/{numeric}/"
#                 count += 1
#             fout.write(json.dumps(data, ensure_ascii=False) + "\n")
    
#     print(f"✅ Đã sửa {count} bài → {out}")

# if __name__ == "__main__":
    # process("test.jsonl")   # đổi tên file của bạn

# 2
# test1 = {"post_id": "UzpfSTYxNTY3MDMzNTY4NTAwOlZLOjI3NDMzMDgxMjg5NzAzMjI5", "label": "[李清照](https://fanti.dugushici.com/ancient_authors/536)**聲聲慢--**梧桐更兼細雨，到黃昏、點點滴滴。這次第，怎一個愁字了得！", "images": ["https://scontent.fhan3-3.fna.fbcdn.net/v/t39.30808-6/775154512_122239028264567785_2933239660605374770_n.jpg?stp=dst-jpg_tt6&cstp=mx1192x1498&ctp=s640x640&_nc_cat=101&ccb=1-7&_nc_sid=aa7b47&_nc_ohc=QE4EqHaOX00Q7kNvwGUVhvz&_nc_oc=AdppyogEWszKBj76gYEgs7od5GvGsYkjZlJnLJn7E3bRmjhyRmqjb32o5DqeZiLAc8A&_nc_zt=23&_nc_ht=scontent.fhan3-3.fna&_nc_gid=q7yQftQN4FSD3bsKENYslA&_nc_ss=7b2a8&oh=00_AQH9TiZ63Q-sngU1mN9IwF_PPmvzdfU3HYct8XQIIJgk_A&oe=6A8D1DE8"]}
# group_1 = "549457308456387"
# url1 = f"https://www.facebook.com/groups/{group_1}/posts/{get_numeric_post_id(test1["post_id"])}/"
# print (url1)

# line 99999 in valid.jsonl
test2 = {"post_id": "UzpfSTEwMDA0NTMwNzgzNTkwOTpWSzozMDg0MTY5MTIxNjg3Nzg1", "label": "相思\n爬上我心底", "images": ["https://scontent.fhan3-4.fna.fbcdn.net/v/t1.6435-9/122431495_194028892117371_6080227858881684664_n.jpg?stp=dst-jpg_tt6&cstp=mx1072x1440&ctp=p526x296&_nc_cat=104&ccb=1-7&_nc_sid=536f4a&_nc_ohc=NaAOfoODvzAQ7kNvwED_uJw&_nc_oc=Ador4BxKQ0JXSStma52jJHc3h0FBTC0mBKGFpQZi0mu9RT2rCA3tL5JJIJyNcZIdfck&_nc_zt=23&_nc_ht=scontent.fhan3-4.fna&_nc_gid=jQCCA4rwUFLqhJi19sqoRg&_nc_ss=7b2a8&oh=00_AQIYcOW7NOrav0D2d-SJ2slpX91Utt5suLcp46uuR8ttKg&oe=6ABB9BE3"]}
group_2 = "549457308456387"
url2 = f"https://www.facebook.com/groups/{group_2}/posts/{get_numeric_post_id(test2["post_id"])}/"
print (url2)
