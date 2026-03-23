---
name: volcengine-voice-clone
description: 火山引擎声音克隆技能。支持音色训练（voice_clone）和语音合成（TTS）。根据参考音频训练音色，然后用克隆的声音合成任意文本。
user-invocable: true
argument_hint: "[训练|TTS] [参数...]"
---

# 火山引擎声音克隆技能

## 凭据信息

```
APP ID: 2392997376
Access Token: 6JM7wzP2NIP5QDA_uhoxU4DfaFJBhNMB
Speaker ID: S_fFGuxuvX1
```

## 接口信息

| 接口 | URL | 说明 |
|------|-----|------|
| 音色训练 | `POST https://openspeech.bytedance.com/api/v3/tts/voice_clone` | 提交音频进行训练 |
| 状态查询 | `POST https://openspeech.bytedance.com/api/v3/tts/get_voice` | 查询训练状态 |
| TTS 合成 | `POST https://openspeech.bytedance.com/api/v3/tts/unidirectional` | 用音色合成语音 |

## 请求头

```
Content-Type: application/json
X-Api-App-Key: 2392997376
X-Api-Access-Key: 6JM7wzP2NIP5QDA_uhoxU4DfaFJBhNMB
X-Api-Request-Id: <uuid随机字符串>
```

## TTS Resource-ID

| 模型 | Resource-ID |
|------|-------------|
| 声音复刻 ICL 2.0 | `seed-icl-2.0` |
| 声音复刻 ICL 1.0 | `seed-icl-1.0` |

## TTS 请求 Body 格式

```json
{
    "user": {"uid": "test_user"},
    "req_params": {
        "text": "要合成的文本",
        "speaker": "S_fFGuxuvX1",
        "audio_params": {
            "format": "mp3",
            "sample_rate": 24000
        }
    }
}
```

## TTS 响应解析

响应格式：多个 JSON 对象拼接（不是 SSE）
- `code: 0` + `data`: 音频数据（base64）
- `code: 20000000`: 合成完成

解析方法：正则匹配所有 `{...}` 对象，提取 `code=0` 的 `data` 字段，合并后 base64 解码

## 使用示例

### 训练音色
```python
POST /api/v3/tts/voice_clone
Body: {
    "speaker_id": "S_fFGuxuvX1",
    "audio": {
        "data": "<base64音频>",
        "format": "m4a"
    },
    "language": 0
}
```

### TTS 合成
```python
POST /api/v3/tts/unidirectional
Headers: X-Api-Resource-Id: seed-icl-2.0
Body: {
    "user": {"uid": "test_user"},
    "req_params": {
        "text": "要合成的文本",
        "speaker": "S_fFGuxuvX1",
        "audio_params": {"format": "mp3", "sample_rate": 24000}
    }
}
```

## 错误处理

| 错误码 | 说明 | 解决方案 |
|--------|------|----------|
| 45000030 | 资源未授权 | 检查 APP 是否开通了对应服务 |
| 55000000 | resource ID mismatched | speaker_id 和 Resource-ID 不匹配 |

## 备注

- 训练成功后返回 `status=2` 或 `status=4`
- TTS 必须使用 `seed-icl-2.0` 作为 Resource-ID
- 响应格式是多 JSON 拼接，需要用正则 `\{[^{}]*\}` 匹配
