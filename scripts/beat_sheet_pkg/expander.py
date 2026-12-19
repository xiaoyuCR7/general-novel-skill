# -*- coding: utf-8 -*-
"""Beat 五维度扩写提示生成与情绪过渡技巧。"""

import re
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .constants import BEAT_SHEET_DIR
from .io_utils import load_json, read_text


def cmd_expand(book_dir: Path, chapter: int, beat_id: int, args) -> Dict[str, Any]:
    """expand 命令 — 为指定 Beat 生成五维度扩写提示。

    五维度：
      1. 角色维度：出场角色当前状态、动机、关系张力
      2. 场景维度：环境细节、感官描写方向
      3. 情绪维度：本 Beat 情绪目标、与前 Beat 的情绪衔接
      4. 动作维度：关键动作序列、身体细节建议
      5. 对话维度：对话目的、信息差、潜台词方向

    输出 Markdown 格式提示。
    """
    result = {
        "chapter": chapter,
        "beat_id": beat_id,
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
    }

    # 读取 Beat Sheet
    beat_sheet_path = book_dir / BEAT_SHEET_DIR / f"beat_ch{chapter:03d}.json"
    beat_sheet = load_json(beat_sheet_path)
    if not beat_sheet:
        result["ok"] = False
        result["error"] = f"未找到 Beat Sheet：{beat_sheet_path}。请先执行 generate 命令。"
        return result

    beats = beat_sheet.get("beats", [])
    beat = None
    for b in beats:
        if b["id"] == beat_id:
            beat = b
            break

    if not beat:
        result["ok"] = False
        result["error"] = f"Beat Sheet 中不存在 Beat {beat_id}（共 {len(beats)} 个 Beat）"
        return result

    # 读取角色状态（用于角色维度提示）
    char_state_path = book_dir / "追踪" / "角色状态.md"
    char_state = read_text(char_state_path) or ""

    # 读取前一章摘要（用于上下文衔接）
    prev_ch_summary = ""
    prev_summary_path = book_dir / "追踪" / "章节摘要.md"
    if prev_summary_path.exists():
        summary_text = read_text(prev_summary_path) or ""
        # 提取前一章摘要
        blocks = re.split(r"\n### 第(\d+)章", summary_text)
        for i in range(1, len(blocks), 2):
            try:
                ch_num = int(blocks[i])
                if ch_num == chapter - 1:
                    prev_ch_summary = blocks[i + 1] if i + 1 < len(blocks) else ""
                    break
            except ValueError:
                continue

    # 生成五维度提示
    prompt_lines = _generate_expand_prompt(
        beat=beat,
        beat_sheet=beat_sheet,
        char_state=char_state,
        prev_summary=prev_ch_summary,
        chapter=chapter,
    )

    result["ok"] = True
    result["prompt"] = prompt_lines
    return result

def _generate_expand_prompt(
    beat: Dict,
    beat_sheet: Dict,
    char_state: str,
    prev_summary: str,
    chapter: int,
) -> str:
    """生成五维度扩写提示的 Markdown 文本。"""
    lines = []
    beat_id = beat["id"]
    total_beats = beat_sheet["total_beats"]
    title = beat_sheet["title"]

    lines.append(f"# Beat {beat_id} 扩写提示 — 第{chapter}章「{title}」")
    lines.append("")
    lines.append(f"**Beat 名称**：{beat['name']}")
    lines.append(f"**场景类型**：{beat['scene_type']}")
    lines.append(f"**目标情绪**：{beat['emotion']}")
    lines.append(f"**目标字数**：{beat['target_chars']}字")
    lines.append(f"**位置**：第 {beat_id}/{total_beats} 拍")
    lines.append("")

    if beat.get("key_elements"):
        lines.append(f"**关键元素**：{', '.join(beat['key_elements'])}")
        lines.append("")

    if beat.get("outline_ref"):
        lines.append(f"**章纲引用**：{beat['outline_ref']}")
        lines.append("")

    # --- 维度一：角色 ---
    lines.append("---")
    lines.append("")
    lines.append("## 维度一：角色")
    lines.append("")

    elements = beat.get("key_elements", [])
    if elements:
        lines.append(f"**出场角色**：{', '.join(elements)}")
        lines.append("")
        for elem in elements:
            # 尝试从角色状态中查找该角色
            char_info = _lookup_char_state(char_state, elem)
            if char_info:
                lines.append(f"- {elem}：{char_info[:100]}")
            else:
                lines.append(f"- {elem}：需补充当前状态与动机")
            # 关系张力提示
            if len(elements) > 1:
                other_chars = [e for e in elements if e != elem]
                for other in other_chars[:2]:
                    lines.append(f"  - 与 {other} 的关系张力：需明确当前态度（对抗/合作/试探）")
    else:
        lines.append("本章拍未明确标注出场角色，请根据章纲补充。")

    lines.append("")

    # --- 维度二：场景 ---
    lines.append("---")
    lines.append("")
    lines.append("## 维度二：场景")
    lines.append("")

    scene_type = beat.get("scene_type", "场景")
    lines.append(f"**场景类型**：{scene_type}")
    lines.append("")

    if scene_type == "对话":
        lines.append("**场景描写方向**：")
        lines.append("- 对话发生的空间：室内/室外/半封闭")
        lines.append("- 光线与氛围：时间对应的光照条件")
        lines.append("- 声音环境：安静/嘈杂/自然声（风/雨/虫鸣）")
        lines.append("- 角色位置关系：面对面/侧面/背对，距离远近")
    elif scene_type == "动作":
        lines.append("**场景描写方向**：")
        lines.append("- 空间布局：障碍物、通道、高低差")
        lines.append("- 地面材质：影响脚步声和动作质感")
        lines.append("- 环境危险因素：可利用的地形/物品")
        lines.append("- 光影变化：动作过程中的光影变化")
    elif scene_type == "心理":
        lines.append("**场景描写方向**：")
        lines.append("- 内心空间的具象化：记忆画面、意象闪回")
        lines.append("- 外部环境映射内心：天气/光线暗示情绪")
        lines.append("- 身体微反应：呼吸、手指、眼神等生理反应")
    else:
        lines.append("**场景描写方向**：")
        lines.append("- 时空定位：明确的时间、地点、天气")
        lines.append("- 感官层次：视觉 > 听觉 > 触觉 > 嗅觉 > 味觉（至少覆盖前两层）")
        lines.append("- 环境氛围：与目标情绪「{0}」一致的环境细节".format(beat.get("emotion", "")))

    lines.append("")

    # --- 维度三：情绪 ---
    lines.append("---")
    lines.append("")
    lines.append("## 维度三：情绪")
    lines.append("")

    target_emotion = beat.get("emotion", "平静")
    lines.append(f"**本拍目标情绪**：{target_emotion}")
    lines.append("")

    # 情绪衔接
    emotion_curve = beat_sheet.get("emotion_curve", [])
    if beat_id > 1 and len(emotion_curve) >= beat_id:
        prev_emotion = emotion_curve[beat_id - 2]
        lines.append(f"**前一拍情绪**：{prev_emotion}")
        if prev_emotion == target_emotion:
            lines.append(f"- 情绪延续：保持「{prev_emotion}」基调，在细节中递进变化")
        else:
            lines.append(f"- 情绪转换：从「{prev_emotion}」过渡到「{target_emotion}」")
            lines.append(f"- 转换方式：通过 {get_emotion_transition(prev_emotion, target_emotion)} 实现平滑过渡")
    else:
        lines.append("- 章首 Beat：直接建立目标情绪基调")

    if beat_id < total_beats and len(emotion_curve) >= beat_id:
        next_emotion = emotion_curve[beat_id]
        lines.append(f"**下一拍情绪**：{next_emotion}")
        lines.append(f"- 本拍末尾需为「{next_emotion}」做铺垫")

    lines.append("")
    lines.append("**情绪实现手法建议**：")
    for technique in get_emotion_techniques(target_emotion):
        lines.append(f"- {technique}")

    lines.append("")

    # --- 维度四：动作 ---
    lines.append("---")
    lines.append("")
    lines.append("## 维度四：动作")
    lines.append("")

    if scene_type == "动作":
        lines.append("**关键动作序列**：")
        lines.append("- 起手/预备动作（建立张力）")
        lines.append("- 核心动作（高光时刻，需细致描写）")
        lines.append("- 动作结果（对手反应/环境变化）")
        lines.append("- 收招/余势（动作结束后的身体状态）")
        lines.append("")
        lines.append("**身体细节建议**：")
        lines.append("- 呼吸节奏：紧张时短促，发力时屏气")
        lines.append("- 肌肉紧张度：握拳/咬牙/肩膀耸起")
        lines.append("- 视线追踪：盯住目标还是扫视全局")
    elif scene_type == "对话":
        lines.append("**关键动作序列**：")
        lines.append("- 角色在对话中的微动作（打断/转身/走近/退后）")
        lines.append("- 手势与表情配合对话节奏")
        lines.append("- 对话间隙的身体语言（沉默时的动作）")
        lines.append("")
        lines.append("**身体细节建议**：")
        lines.append("- 眼神变化：回避/直视/游移")
        lines.append("- 姿势变化：前倾/后仰/交叉双臂")
        lines.append("- 手部动作：握拳/松开/摆弄物品")
    else:
        lines.append("**关键动作序列**：")
        lines.append("- 角色进入场景的动作（开门/走入/抬头）")
        lines.append("- 核心行为动作（观察/操作/等待）")
        lines.append("- 离开/转换前的收束动作")
        lines.append("")
        lines.append("**身体细节建议**：")
        lines.append("- 姿态与神态：体现角色当前心理状态")
        lines.append("- 步态与节奏：匆忙/从容/犹豫")

    lines.append("")

    # --- 维度五：对话 ---
    lines.append("---")
    lines.append("")
    lines.append("## 维度五：对话")
    lines.append("")

    if scene_type == "对话":
        lines.append("**对话目的**：推进冲突/揭示信息/建立关系/试探底牌")
        lines.append("")
        lines.append("**信息差设计**：")
        lines.append("- 读者知道但角色不知道（悬念/紧张）")
        lines.append("- 角色知道但读者不知道（揭秘/反转）")
        lines.append("- 不同角色掌握不同信息（信息不对称博弈）")
        lines.append("")
        lines.append("**潜台词方向**：")
        lines.append("- 表面意思 vs 真实意图的分层")
        lines.append("- 未说出口的话（用省略号/动作替代）")
        lines.append("- 对话中的权力博弈（谁主导、谁回避）")
    else:
        lines.append("**对话目的**：辅助叙事推进（少量对话点缀）")
        lines.append("")
        lines.append("本拍以非对话场景为主，对话应当：")
        lines.append("- 精简有力，不超过 3 轮交锋")
        lines.append("- 每句对话都承载信息或推动情节")
        lines.append("- 避免无意义的寒暄和废话")

    if beat.get("hook"):
        lines.append("")
        lines.append(f"**本拍钩子**：{beat['hook']}")

    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append(f"*Beat {beat_id}/{total_beats} | 目标字数：{beat['target_chars']}字*")

    return "\n".join(lines)

def _lookup_char_state(char_state_text: str, char_name: str) -> str:
    """从角色状态文件中查找指定角色的状态描述。"""
    if not char_state_text:
        return ""

    # 按 ## 角色名 分节查找
    sections = re.split(r"\n##\s*", char_state_text)
    for sec in sections:
        lines = sec.strip().split("\n", 1)
        name = lines[0].strip()
        if name == char_name or char_name in name:
            return lines[1].strip()[:200] if len(lines) > 1 else "有记录，详见角色状态文件"

    return ""

def get_emotion_transition(from_emotion: str, to_emotion: str) -> str:
    """获取两个情绪之间的推荐过渡方式。"""
    transitions = {
        ("平静", "紧张"): "外部事件触发（突然声响、意外消息、不安预感）",
        ("紧张", "爆发"): "导火索事件（忍无可忍、真相揭晓、威胁升级）",
        ("爆发", "回落"): "能量耗尽/外部干预（被制止、局面变化、体力不支）",
        ("回落", "悬念"): "新信息出现（意想不到的发现、未解的细节）",
        ("悬念", "紧张"): "悬念开始应验（预感成真、危险逼近）",
        ("悲伤", "愤怒"): "悲痛转化为力量（不甘心、追究责任）",
        ("愤怒", "平静"): "压抑/无奈接受/决意放下",
    }

    key = (from_emotion, to_emotion)
    if key in transitions:
        return transitions[key]

    # 通用过渡
    calm = {"平静", "安宁", "温馨", "温暖", "温情"}
    intense = {"爆发", "震惊", "绝望", "愤怒", "恐惧", "杀意"}
    negative = {"紧张", "焦虑", "悲伤", "压抑", "警惕"}

    if from_emotion in calm and to_emotion in intense:
        return "外部突发事件打破平静（转折/意外）"
    elif from_emotion in intense and to_emotion in calm:
        return "情绪释放后自然回落（呼吸平复、时间流逝）"
    elif from_emotion in negative and to_emotion in calm:
        return "问题暂时解决/转移注意力"
    else:
        return "通过场景切换和角色反应自然过渡"

def get_emotion_techniques(emotion: str) -> List[str]:
    """获取实现指定情绪的写作技巧建议。"""
    techniques_map = {
        "紧张": [
            "短句加速节奏（动词密集、形容词减少）",
            "时间感压缩（'一秒' '瞬间' '来不及'）",
            "感官收窄（聚焦单一感官：耳鸣/心跳/视线模糊）",
            "环境暗示（光线变暗、空间收紧、气温骤降）",
        ],
        "爆发": [
            "动作爆裂化（短促有力的动词，避免修饰）",
            "情绪外化（喊叫、摔打、身体不受控）",
            "时间慢镜头（关键动作逐帧描写）",
            "环境共振（物品震颤、空气凝固、草木倒伏）",
        ],
        "平静": [
            "长句营造舒缓节奏（环境描写+呼吸感）",
            "感官全开（视觉+听觉+触觉的层次描写）",
            "时间感拉长（'很久' '缓慢' '似乎没有尽头'）",
            "对比暗示（表面平静下的暗流）",
        ],
        "悲伤": [
            "身体语言代替直接表达（低头、沉默、手抖）",
            "环境呼应（雨、灰蒙蒙的天、落叶）",
            "时间停滞感（时钟不走、空气凝固）",
            "日常行为的断裂（杯中的茶凉了、筷子停在半空）",
        ],
        "悬念": [
            "信息不完整（只给碎片，让读者拼凑）",
            "延迟满足（关键时刻被打断/视角切换）",
            "暗示与伏笔（看似无关的细节埋线）",
            "结尾留白（最后一句话引发新问题）",
        ],
        "温暖": [
            "触觉细节（温度、柔软、重量）",
            "光影描写（暖色、柔光、逆光轮廓）",
            "微小动作（轻拍、注视、靠近）",
            "日常细节中的情感（一杯热茶、一件外套）",
        ],
        "愤怒": [
            "身体反应先行（瞳孔收缩、太阳穴跳动、牙关紧咬）",
            "声音变化（压低/颤抖/突然拔高）",
            "破坏性动作（握碎杯子、踩裂地板）",
            "语言克制与爆发的对比",
        ],
    }

    return techniques_map.get(emotion, [
        "通过角色内心独白直接传达情绪",
        "用环境描写暗示情绪基调",
        "通过其他角色的反应侧面烘托",
        "在对话和动作中自然流露",
    ])
