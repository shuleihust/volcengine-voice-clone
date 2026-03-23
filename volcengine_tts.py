#!/usr/bin/env python3
"""
火山引擎声音克隆 & TTS 合成脚本

用法:
    # 训练音色
    python3 volcengine_tts.py train --audio /path/to/audio.m4a

    # TTS 合成
    python3 volcengine_tts.py synthesize --text "要合成的文本" --output output.mp3

    # 一步完成（训练 + 合成）
    python3 volcengine_tts.py full --audio /path/to/audio.m4a --text "要合成的文本" --output output.mp3
"""

import requests
import json
import base64
import uuid
import re
import argparse
import sys
import os

# 从 .env 读取凭据
def load_env():
    env_path = os.path.expanduser("~/.openclaw/.env")
    env_vars = {}
    if os.path.exists(env_path):
        with open(env_path) as f:
            for line in f:
                line = line.strip()
                if "=" in line and not line.startswith("#"):
                    k, v = line.split("=", 1)
                    env_vars[k] = v.strip()
    return env_vars

env = load_env()

APP_ID = env.get("VOLCENGINE_APP_ID", "2392997376")
ACCESS_TOKEN = env.get("VOLCENGINE_ACCESS_TOKEN", "6JM7wzP2NIP5QDA_uhoxU4DfaFJBhNMB")
SPEAKER_ID = env.get("VOLCENGINE_SPEAKER_ID", "S_fFGuxuvX1")

# API 端点
TRAIN_URL = "https://openspeech.bytedance.com/api/v3/tts/voice_clone"
QUERY_URL = "https://openspeech.bytedance.com/api/v3/tts/get_voice"
TTS_URL = "https://openspeech.bytedance.com/api/v3/tts/unidirectional"


def get_headers():
    return {
        "Content-Type": "application/json",
        "X-Api-App-Key": APP_ID,
        "X-Api-Access-Key": ACCESS_TOKEN,
        "X-Api-Request-Id": str(uuid.uuid4()),
    }


def query_voice_status(speaker_id: str) -> dict:
    """查询音色训练状态"""
    resp = requests.post(QUERY_URL, headers=get_headers(), json={"speaker_id": speaker_id}, timeout=30)
    if resp.status_code == 200:
        return resp.json()
    return None


def train_voice(speaker_id: str, audio_path: str, language: int = 0) -> dict:
    """
    训练音色
    
    Args:
        speaker_id: 音色ID
        audio_path: 音频文件路径
        language: 语种 (0=中文, 1=英文, 2=日语, 3=西班牙语, 4=印尼语, 5=葡萄牙语, 6=德语, 7=法语)
    
    Returns:
        训练结果
    """
    with open(audio_path, "rb") as f:
        audio_b64 = base64.b64encode(f.read()).decode("utf-8")
    
    fmt = audio_path.rsplit(".", 1)[-1].lower()
    
    payload = {
        "speaker_id": speaker_id,
        "audio": {
            "data": audio_b64,
            "format": fmt,
        },
        "language": language,
    }
    
    print(f"🎙️ 提交音色训练: speaker_id={speaker_id}")
    resp = requests.post(TRAIN_URL, headers=get_headers(), json=payload, timeout=120)
    
    if resp.status_code == 200:
        result = resp.json()
        status = result.get("status")
        print(f"   ✅ 训练完成! status={status}")
        print(f"   📊 剩余训练次数: {result.get('available_training_times')}")
        
        # 提取 demo_audio
        for s in result.get("speaker_status", []):
            if s.get("demo_audio"):
                print(f"   🎵 Demo: {s['demo_audio'][:80]}...")
        
        return result
    else:
        print(f"   ❌ 训练失败: {resp.status_code} - {resp.text}")
        return None


def synthesize_speech(text: str, speaker_id: str = SPEAKER_ID, 
                      resource_id: str = "seed-icl-2.0",
                      output_path: str = None) -> bytes:
    """
    TTS 合成
    
    Args:
        text: 要合成的文本
        speaker_id: 音色ID
        resource_id: 资源ID (seed-icl-2.0 或 seed-icl-1.0)
        output_path: 输出文件路径
    
    Returns:
        音频数据 (bytes)
    """
    headers = get_headers()
    headers["X-Api-Resource-Id"] = resource_id
    
    payload = {
        "user": {"uid": "test_user"},
        "req_params": {
            "text": text,
            "speaker": speaker_id,
            "audio_params": {
                "format": "mp3",
                "sample_rate": 24000,
            }
        }
    }
    
    print(f"🔊 TTS 合成: speaker={speaker_id}, resource={resource_id}")
    print(f"   文本: {text[:50]}...")
    
    resp = requests.post(TTS_URL, headers=headers, json=payload, timeout=60, stream=True)
    
    if resp.status_code != 200:
        print(f"   ❌ 请求失败: {resp.status_code}")
        return None
    
    # 收集响应数据
    full_data = b""
    for chunk in resp.iter_content(chunk_size=None):
        if chunk:
            full_data += chunk
    
    # 解析多个 JSON 对象（响应是多 JSON 拼接格式）
    text_content = full_data.decode("utf-8")
    json_pattern = r'\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}'
    matches = re.findall(json_pattern, text_content)
    
    audio_chunks = []
    for m in matches:
        try:
            obj = json.loads(m)
            if obj.get("code") == 0 and obj.get("data"):
                audio_chunks.append(obj["data"])
            elif obj.get("code") == 20000000:
                print(f"   ✅ 合成完成!")
                if obj.get("usage"):
                    print(f"   📊 用量: {obj['usage']}")
        except:
            pass
    
    if not audio_chunks:
        print(f"   ❌ 未找到音频数据")
        print(f"   响应: {text_content[:200]}")
        return None
    
    # 合并并解码
    all_b64 = "".join(audio_chunks)
    audio = base64.b64decode(all_b64)
    
    if output_path:
        with open(output_path, "wb") as f:
            f.write(audio)
        print(f"   💾 已保存: {output_path}")
    
    return audio


def main():
    parser = argparse.ArgumentParser(description="火山引擎声音克隆 & TTS")
    subparsers = parser.add_subparsers(dest="command", help="命令")
    
    # 查询状态
    subparsers.add_parser("status", help="查询音色状态")
    
    # 训练
    train_parser = subparsers.add_parser("train", help="训练音色")
    train_parser.add_argument("--audio", "-a", required=True, help="参考音频文件路径")
    train_parser.add_argument("--speaker-id", "-s", default=SPEAKER_ID, help="音色ID")
    train_parser.add_argument("--language", "-l", type=int, default=0, help="语种 (0=中文)")
    
    # TTS 合成
    tts_parser = subparsers.add_parser("synthesize", help="TTS 合成")
    tts_parser.add_argument("--text", "-t", required=True, help="要合成的文本")
    tts_parser.add_argument("--speaker-id", "-s", default=SPEAKER_ID, help="音色ID")
    tts_parser.add_argument("--resource-id", "-r", default="seed-icl-2.0", help="资源ID")
    tts_parser.add_argument("--output", "-o", default="/tmp/output.mp3", help="输出文件")
    
    # 完整流程
    full_parser = subparsers.add_parser("full", help="训练 + 合成")
    full_parser.add_argument("--audio", "-a", required=True, help="参考音频文件")
    full_parser.add_argument("--text", "-t", required=True, help="要合成的文本")
    full_parser.add_argument("--speaker-id", "-s", default=SPEAKER_ID, help="音色ID")
    full_parser.add_argument("--resource-id", "-r", default="seed-icl-2.0", help="资源ID")
    full_parser.add_argument("--output", "-o", default="/tmp/output.mp3", help="输出文件")
    
    args = parser.parse_args()
    
    if args.command == "status":
        print(f"📋 查询音色状态: {SPEAKER_ID}")
        result = query_voice_status(SPEAKER_ID)
        if result:
            print(f"   status: {result.get('status')}")
            print(f"   language: {result.get('language')}")
            print(f"   剩余训练次数: {result.get('available_training_times')}")
        else:
            print("   查询失败")
    
    elif args.command == "train":
        result = train_voice(args.speaker_id, args.audio, args.language)
        if result:
            print("✅ 训练成功!")
        else:
            print("❌ 训练失败")
            sys.exit(1)
    
    elif args.command == "synthesize":
        audio = synthesize_speech(args.text, args.speaker_id, args.resource_id, args.output)
        if audio:
            print(f"✅ TTS 成功! 音频大小: {len(audio)} bytes")
        else:
            print("❌ TTS 失败")
            sys.exit(1)
    
    elif args.command == "full":
        print("=" * 50)
        print("🚀 完整流程: 训练 + 合成")
        print("=" * 50)
        
        print("\n📋 Step 1: 训练音色")
        result = train_voice(args.speaker_id, args.audio)
        if not result:
            print("❌ 训练失败")
            sys.exit(1)
        
        print("\n📋 Step 2: TTS 合成")
        audio = synthesize_speech(args.text, args.speaker_id, args.resource_id, args.output)
        if audio:
            print(f"\n✅ 全部完成! 音频: {args.output}")
        else:
            print("\n❌ TTS 失败")
            sys.exit(1)
    
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
