import os
import base64
import dashscope
from dashscope import MultiModalConversation


def encode_image(image_path):
    with open(image_path, "rb") as image_file:
        return base64.b64encode(image_file.read()).decode('utf-8')


image_path = "./sadvdg.jpg"
base64_image = encode_image(image_path)


dashscope.base_http_api_url = 'https://llm-4echf0yxllknhm20.cn-beijing.maas.aliyuncs.com/api/v1'


messages = [
    {
        'role': 'user',
        'content': [
            {'image': f'data:image/jpeg;base64,{base64_image}'},
            {'text': '请描述这张图片的内容'}
        ]
    }
]

response = MultiModalConversation.call(
    api_key=os.environ.get("DASHSCOPE_API_KEY", ""),
    model='qwen3.6-plus',
    messages=messages,
)


if response.status_code == 200:
    output_text = response.output.choices[0].message.content[0]['text']
    print("模型回复:", output_text)
else:
    print(f"请求失败，状态码: {response.status_code}")
    print("错误信息:", response)