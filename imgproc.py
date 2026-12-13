#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
图片批处理器 V13 多模型版 - 完美多语言 / 5大裁切策略 / 暗黑模式 / 冲突检测
"""

import warnings
warnings.filterwarnings("ignore")  # 屏蔽所有警告
import base64
import io
import json
import os
import queue
import re
import time
import shutil
import sys
import threading
import traceback
import subprocess
import glob
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field, asdict
from datetime import datetime
from pathlib import Path
from typing import Optional

import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog
from PIL import Image, ImageColor, ImageOps, ImageTk, ImageDraw, ImageFont, ImageEnhance

# ---- 主线程预热 ----
# 后台线程里首次 import 某个 C 扩展模块（PIL 的 _imagingmath / _imagingcms 等）在部分
# Windows 环境下可能触发原生崩溃。这里在主线程一次性全部导入，worker 线程只会有缓存命中。
try:  # noqa: F401
    import PIL.ImageChops, PIL.ImageMath, PIL.ImageFilter, PIL.ImageStat, PIL.ImageCms  # noqa: F401
    import PIL.PngImagePlugin, PIL.JpegImagePlugin, PIL.WebPImagePlugin, PIL.BmpImagePlugin  # noqa: F401
    import PIL.TiffImagePlugin, PIL.GifImagePlugin  # noqa: F401
except Exception:
    pass

try:  # noqa: F401
    import numpy  # noqa: F401
    import cv2  # noqa: F401
    HAS_CV2 = True
except Exception:
    HAS_CV2 = False
# ----------------------

if sys.platform == "win32":
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass

try:
    from PIL.Image import Resampling as _RS
    _RESAMPLE = {"nearest": _RS.NEAREST, "bilinear": _RS.BILINEAR,
                 "bicubic": _RS.BICUBIC, "lanczos": _RS.LANCZOS}
except ImportError:
    _RESAMPLE = {"nearest": Image.NEAREST, "bilinear": Image.BILINEAR,
                 "bicubic": Image.BICUBIC, "lanczos": Image.LANCZOS}

try:
    import cv2
    import numpy as np
    HAS_CV2 = True
except ImportError:
    HAS_CV2 = False

HAS_YOLO_SAM = False
YOLO_MODEL = None
SAM_PREDICTOR = None
CURRENT_YOLO_NAME = ""
CURRENT_SAM_NAME = ""
HAS_ULTRALYTICS_SAM = False
HAS_SEGMENT_ANYTHING_SAM = False

SUPPORTED_EXT = {".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tif", ".tiff"}
PRESET_FILE = Path.home() / ".imgtool_presets_v130.json"
SIZE_PRESET_FILE = Path.home() / ".imgtool_sizes_v130.json"
FEATURE_LIB_FILE = Path.home() / ".imgtool_library_v130.json"
CONFIG_FILE = Path.home() / ".imgtool_config_v130.json"
PRESET_VERSION = 130

# ============================================================
# 语言字典 (zh / en / vi)
# ============================================================
LANG = {
    "zh": {
        "title": "图片批处理器 V13 多模型版", "subtitle": "极致交互 · 模型自由切换",
        "tab_basic": "基本设定", "tab_crop": "裁剪方案", "tab_ai": "AI 辅助",
        "tab_enhance": "附加效果", "tab_out": "输出",
        "folder": "文件夹", "browse": "浏览…", "recursive": "含子文件夹",
        "final_size": "📌 全局统一输出尺寸",
        "final_size_hint": "填入如 800x800。无论使用何种裁剪，最终都会按此尺寸适配。",
        "show_result": "👁 预览显示处理后效果",
        "show_box_global": "🔲 预览显示框线 (AI检测框/裁切区)",
        "ai_crop_strategy": "全局裁切策略:", "strat_tight": "紧凑最小包围", "strat_max": "全景视野", "strat_inner": "中心特写", "strat_thirds": "黄金三分", "strat_pad": "均匀留白",
        "rotate": "全局旋转 / 翻转", "angle": "任意角度", "bg": "背景", "flip": "翻转",
        "flip_none": "无", "flip_h": "水平", "flip_v": "垂直", "flip_hv": "双向",
        "scale": "缩放比例", "enable": "启用",
        "scale_hint": "fit:等比缩放 | cover:裁剪填满 | 50%:按比例",
        "auto_contrast": "自动对比度增强 (基础)",
        "auto_wb": "自动白平衡 (纠偏色)",
        "crop_unified": "统一裁剪 (文本)", "crop_enable": "启用统一裁剪",
        "crop_hint": "支持格式：",
        "crop_manual": "手动裁剪", "crop_draw": "✂ 手动画框（当前图）",
        "crop_apply_all": "最后一次框选套用全部", "crop_queue": "逐张框选…",
        "crop_clear": "清空队列", "queue_empty": "队列为空",
        "presets": "方案库", "preset_apply": "套用", "preset_del": "删除",
        "preset_save": "保存当前设置", "preset_import": "导入", "preset_export": "导出",
        "apply_input_ok": "应用输入尺寸",
        "ai_enable": "启用 AI 辅助", "ai_engine": "裁剪算法",
        "engine_yolo": "YOLO + SAM", "engine_lib": "图库匹配 (ORB)",
        "engine_color": "色差检测", "engine_contour": "边缘检测",
        "engine_grabcut": "GrabCut 分割", "engine_center": "中心安全框",
        "ai_warn": "注意:\nAI 功能为传统视觉算法，对复杂背景识别有限，\n建议优先使用手动框选。",
        "ai_box_tuning": "调整检测区域",
        "ai_scale": "外扩/内缩 (%)",
        "ai_offset_x": "位移 X (像素或%)",
        "ai_offset_y": "位移 Y (像素或%)",
        "ai_fix_shape": "固定检测区域比例",
        "ai_box_shape": "检测区目标比例 (16:9 或 800x600)",
        "ai_box_shape_hint": "填比例（如 16:9）或像素尺寸（如 800x600），勾选后每张检测框都会被强制为该形状。",
        "ai_safe_fallback": "调整裁切安全区域",
        "ai_center_size": "安全区大小:",
        "ai_safe_size_hint": "支持：60% | 70%x50% | 800x600",
        "ai_ref_crop": "提取目标至图库", "ai_ref_btn": "提取目标",
        "ai_ref_manage": "管理...", "ai_ref_clear": "清空",
        "ai_ref_count": "图库特征: {n}",
        "ai_review": "对 AI 识别失败/低置信度的图片进行人工复核",
        "ai_use_box": "🎯 检测框转手动微调",
        "ai_enhance": "细节增强 (HDR)",
        "adjust_title": "颜色与光影", "brightness": "亮度", "contrast": "对比度", "saturation": "饱和度",
        "border_title": "边框与圆角", "border_enable": "启用边框",
        "border_size": "宽度", "border_color": "颜色",
        "radius_enable": "启用圆角", "radius_size": "圆角半径 (px)",
        "watermark_title": "文字水印", "wm_enable": "启用文字水印",
        "wm_text": "文字", "wm_pos": "位置", "wm_size": "字号", "wm_opacity": "透明度",
        "out_location": "输出位置", "out_overwrite": "覆盖原文件",
        "out_newdir": "另存新文件夹", "backup_enable": "启用备份", "backup_custom": "备份路径",
        "quality_title": "图像质量", "quality_hint": "画质", "quality_keep": "keep",
        "quality_95": "95 (极清)", "quality_85": "85 (推荐)", "quality_75": "75 (压缩)", "quality_60": "60 (极小)",
        "naming": "命名", "naming_hint": "例如：{stem}_新",
        "preview": "实时预览", "start": "开始处理", "ready": "就绪",
        "lang_label": "语言", "copyright": "© 2024 Chengling.",
        "advanced_opt": "高级", "workers": "并发数", "resample": "重采样",
        "cancel": "取消", "ok": "确定", "reset": "重置", "all": "全选",
        "refresh": "刷新", "get_size": "📋 获取尺寸",
        "btn_center": "居中", "btn_ratio": "比例", "btn_pixel": "像素",
        "btn_pct": "百分比", "btn_margin": "边距", "btn_margin_title": "分边距裁剪",
        "margin_top": "上", "margin_bottom": "下", "margin_left": "左", "margin_right": "右",
        "single_edit": "单图调整:",
        "btn_rot_l": "↺ 左转", "btn_rot_r": "↻ 右转",
        "btn_flip_h": "⇆ 水平", "btn_flip_v": "↕ 垂直",
        "btn_reset_img": "重置本图", "btn_ignore_global": "🚫 取消本图全局",
        "btn_resume_global": "🔄 恢复本图全局", "loading_ai": "处理中...",
        "btn_del_img": "🗑️ 删除此图", "btn_open_folder": "📁 打开所在文件夹",
        "rotate_flip": "旋转/翻转:",
        "rot_left": "↺ 左转", "rot_right": "↻ 右转", "rot_180": "↕ 180°",
        "flip_h_btn": "⇆ 水平", "flip_v_btn": "↕ 垂直",
        "preset_label": "预设:", "apply": "应用", "save_box": "保存框选",
        "lock_ratio": "锁定比例", "force_scale": "强制缩放至此尺寸",
        "direct_size": "直接输入(WxH):", "apply_size": "应用尺寸",
        "width_w": "宽度 W", "height_h": "高度 H",
        "center_snap": "居中吸附", "ratio_lbl": "比例 {r:.2f}",
        "save_size_title": "保存尺寸", "save_size_msg": "当前尺寸: {w}x{h}\n请输入名称:",
        "size_err": "尺寸格式错误: {e}\n请使用如 800x600",
        "confirm": "确认", "get_size_msg": "获取到尺寸: {w}x{h}\n是否填入 [全局统一输出尺寸]？",
        "warn_title": "警告", "warn_no_box": "请先框选有效区域", "free": "自由",
        "original": "原图",
        "crop_examples": ("居中裁剪: center:800x800\n按比例居中裁剪: ratio:16:9\n绝对像素: box:100,50,900,650\n百分比: percent:10,10,90,90\n边距: margin:20,20,20,20"),
        "out_dir_label": "输出目录", "format_label": "格式", "format_keep": "保持原格式",
        "found_n": "发现 {n} 张图片", "empty_dir": "空",
        "ai_ready": "AI 引擎加载成功，可在智能算法中开启",
        "ai_not_ready": "AI 不可用 ({m})，已静默降级为本地算法。",
        "ai_yolo_missing": "模型未加载，将自动降级到图库/色差算法",
        "result_title": "处理结果", "result_ok_fail": "成功 {ok}，失败 {fail}",
        "result_out": "输出: {p}", "result_bak": "备份: {p}",
        "result_errors": "\n\n错误:\n",
        "ai_review_q": "有 {n} 张图片 AI 判定失败或置信度低。\n是否现在进行人工复核微调？",
        "review_remind": "复核提醒", "review_done": "复核结束",
        "review_done_msg": "已保存人工复核的裁剪框。\n请点击【开始处理】重新导出这些图片。",
        "delete_confirm": "确认删除", "delete_ask": "确定要删除图片 {name} 吗？\n此操作不可恢复！",
        "delete_err": "删除失败: {e}", "processing": "处理中...",
        "extract_need_cv2": "未安装 opencv，无法提取特征。",
        "extract_title": "框选要加入图库的目标",
        "extract_ok": "成功", "extract_ok_msg": "已提取目标特征！当前图库共有 {n} 个特征。\n提示：切换到 'lib' 引擎即可生效。",
        "clear_lib_q": "确定要清空图库吗？", "clear_lib_title": "确认",
        "queue_manual": "{n} 张手动", "queue_global": "全局", "queue_prefix": "队列: ",
        "apply_all_ok": "完成", "apply_all_msg": "已将最近一次手动框选应用到全部图片。",
        "no_manual": "当前没有手动框选记录，请先画框。",
        "no_files": "请先选择文件夹且确保有图片。",
        "apply_one_msg": "已将该手动框选作为全局模板，并套用到全部图片。",
        "smart_no_box": "未能精准识别，已为您生成中心安全框。\n请在接下来的窗口中手动微调。",
        "pick_folder_title": "文件夹", "pick_out_title": "另存新文件夹", "pick_bak_title": "备份路径",
        "save_preset_title": "保存方案", "save_preset_name": "名称:",
        "saved_preset": "已保存: {n}", "delete_preset_q": "删除 {n}？",
        "imported_presets": "已导入 {n} 个方案", "exported": "已导出到 {p}",
        "size_hint": "支持 60%、70%x50%、800x600 等格式",
        "prev_orig_tag": "原图",
        "model_combo": "AI 模型组合选择", "yolo_label": "检测模型 (YOLO):", "sam_label": "分割模型 (SAM):",
        "yolo_n": "极速, 精度一般", "yolo_s": "均衡, 推荐", "yolo_m": "较慢, 精度高", "yolo_l": "很慢, 精度极高",
        "sam_mobile": "极速, 精度良好", "sam_vit_b": "较慢, 精度极高",
        "tag_detect": "检测框", "tag_safe": "安全框", "tag_crop": "裁切区",
        "tag_orig": "[原图]", "tag_manual": "[手动]", "tag_global": "[全局]",
        "tag_adjust": "[独立调整]", "tag_ignored": "[已恢复原图]", "tag_box_only": "[检测框]",
        "settings_title": "设置", "remember_config": "记住上次的配置参数", 
        "clear_manual_after_run": "处理完成后自动清空手动裁剪队列",
        "auto_load_folder": "启动时自动加载上次的文件夹", "default_backup": "默认启用原文件备份",
        "settings_tab_general": "通用", "settings_tab_defaults": "默认项", "settings_tab_advanced": "高级",
        "settings_theme": "界面主题", "theme_light": "☀ 浅色", "theme_dark": "🌙 深色",
        "save_apply": "💾 保存并应用",
        "settings_box_data": "数据与记忆", "settings_box_default": "处理默认项",
        "default_quality": "默认画质", "default_format": "默认格式", "default_workers": "默认并发数",
        "restore_default": "恢复默认设置", "clear_cache": "清理预览缓存", "cache_cleared": "预览缓存已清空。",
        "reset_ask": "恢复默认", "reset_confirm_msg": "确定要清除所有记忆的配置并恢复默认吗？\n(重启软件后生效)",
        "reset_ok": "已清除配置！请手动重启软件。", "reset_err": "错误",
        "conflict_title": "方案冲突", "conflict_msg": "检测到同时启用了多种裁剪方式（文本裁剪 / AI 辅助 / 手动队列）。\n\n系统将按以下优先级执行：\n手动队列 > AI 辅助 > 文本裁剪。\n\n是否继续处理？",
        "snap_enable": "🧲 吸附"
    },
    "en": {
        "title": "Image Batch Processor V13", "subtitle": "Refined UX · Switch Models Freely",
        "tab_basic": "Basic", "tab_crop": "Crop", "tab_ai": "AI Assist", "tab_enhance": "Effects", "tab_out": "Output",
        "folder": "Folder", "browse": "Browse…", "recursive": "Include subfolders",
        "final_size": "📌 Global Output Size", "final_size_hint": "e.g. 800x800. Leave empty to keep original.",
        "show_result": "👁 Show processed", "show_box_global": "🔲 Show box on preview",
        "ai_crop_strategy": "Global Crop Strategy:", "strat_tight": "Tight Bounding Box", "strat_max": "Maximize View", "strat_inner": "Center Close-up", "strat_thirds": "Rule of Thirds", "strat_pad": "Uniform Padding",
        "rotate": "Global Rotate / Flip", "angle": "Angle", "bg": "Background", "flip": "Flip",
        "flip_none": "None", "flip_h": "Horizontal", "flip_v": "Vertical", "flip_hv": "Both",
        "scale": "Scale", "enable": "Enable", "scale_hint": "fit:keep ratio | cover:crop fill | 50%:ratio",
        "auto_contrast": "Auto contrast", "auto_wb": "Auto white balance",
        "crop_unified": "Unified Crop (text)", "crop_enable": "Enable unified crop", "crop_hint": "Formats: ",
        "crop_manual": "Manual Crop", "crop_draw": "✂ Draw (current)", "crop_apply_all": "Apply last box to all",
        "crop_queue": "Queue per image…", "crop_clear": "Clear queue", "queue_empty": "Queue empty",
        "presets": "Presets", "preset_apply": "Apply", "preset_del": "Delete",
        "preset_save": "Save current", "preset_import": "Import", "preset_export": "Export",
        "apply_input_ok": "Apply Input Size",
        "ai_enable": "Enable AI Assist", "ai_engine": "Crop Engine",
        "engine_yolo": "YOLO + SAM", "engine_lib": "Library match (ORB)", "engine_color": "Color diff",
        "engine_contour": "Edge detection", "engine_grabcut": "GrabCut", "engine_center": "Center safe box",
        "ai_warn": "Note:\nAI may struggle with complex backgrounds.",
        "ai_box_tuning": "Adjust Detection Area", "ai_scale": "Expand/Shrink (%)", "ai_offset_x": "Offset X (px or %)",
        "ai_offset_y": "Offset Y (px or %)", "ai_fix_shape": "Fix Detection Area Ratio", "ai_box_shape": "Detection Area Target",
        "ai_box_shape_hint": "Enter a ratio (e.g. 16:9) or a pixel size (e.g. 800x600). When enabled, every detection box is forced to this shape.",
        "ai_safe_fallback": "Adjust Safe Crop Area", "ai_center_size": "Safe Area Size:", "ai_ref_crop": "Extract target to library",
        "ai_safe_size_hint": "Supported: 60% | 70%x50% | 800x600",
        "ai_ref_btn": "Extract", "ai_ref_manage": "Manage", "ai_ref_clear": "Clear", "ai_ref_count": "Library features: {n}",
        "ai_review": "Manual review for low-confidence AI results", 
        "ai_use_box": "🎯 Box → manual tune",
        "ai_enhance": "Detail enhance (HDR)", 
        "adjust_title": "Color & Tone", "brightness": "Brightness", "contrast": "Contrast", "saturation": "Saturation",
        "border_title": "Border & Radius", "border_enable": "Enable border", "border_size": "Width", "border_color": "Color",
        "radius_enable": "Enable radius", "radius_size": "Radius (px)", "watermark_title": "Watermark", "wm_enable": "Enable watermark",
        "wm_text": "Text", "wm_pos": "Position", "wm_size": "Font size", "wm_opacity": "Opacity",
        "out_location": "Output Location", "out_overwrite": "Overwrite original", "out_newdir": "Save to new folder",
        "backup_enable": "Enable backup", "backup_custom": "Backup path",
        "quality_title": "Quality", "quality_hint": "Quality", "quality_keep": "keep",
        "quality_95": "95 (High)", "quality_85": "85 (Recommended)", "quality_75": "75 (Compressed)", "quality_60": "60 (Small)",
        "naming": "Naming", "naming_hint": "e.g. {stem}_new",
        "preview": "Live preview", "start": "Start", "ready": "Ready", "lang_label": "Language", "copyright": "© 2024 Chengling.",
        "advanced_opt": "Advanced", "workers": "Workers", "resample": "Resample",
        "cancel": "Cancel", "ok": "OK", "reset": "Reset", "all": "All", "refresh": "Refresh", "get_size": "📋 Get size",
        "btn_center": "Center", "btn_ratio": "Ratio", "btn_pixel": "Pixel", "btn_pct": "Percent", "btn_margin": "Margin",
        "btn_margin_title": "Margin crop",
        "margin_top": "Top", "margin_bottom": "Bottom", "margin_left": "Left", "margin_right": "Right",
        "single_edit": "Single edit:", "btn_rot_l": "↺ Left", "btn_rot_r": "↻ Right",
        "btn_flip_h": "⇆ H", "btn_flip_v": "↕ V", "btn_reset_img": "Reset",
        "btn_ignore_global": "🚫 Ignore global", "btn_resume_global": "🔄 Resume global", "loading_ai": "Processing...",
        "btn_del_img": "🗑️ Delete", "btn_open_folder": "📁 Open folder", 
        "rotate_flip": "Rotate/Flip:", "rot_left": "↺ Left", "rot_right": "↻ Right", "rot_180": "↕ 180°",
        "flip_h_btn": "⇆ H", "flip_v_btn": "↕ V",
        "preset_label": "Preset:", "apply": "Apply", "save_box": "Save box", "lock_ratio": "Lock ratio", "force_scale": "Force scale",
        "direct_size": "Input (WxH):", "apply_size": "Apply size", "width_w": "Width W", "height_h": "Height H",
        "center_snap": "Center snap", "ratio_lbl": "Ratio {r:.2f}",
        "save_size_title": "Save size", "save_size_msg": "Current: {w}x{h}\nEnter name:",
        "size_err": "Invalid size: {e}\nUse e.g. 800x600",
        "confirm": "Confirm", "get_size_msg": "Size: {w}x{h}\nUse as global?",
        "warn_title": "Warning", "warn_no_box": "Please select a valid region first", "free": "Free",
        "original": "Original", "crop_examples": "Center: center:800x800\nRatio: ratio:16:9\nAbsolute: box:100,50,900,650\nPercent: percent:10,10,90,90\nMargin: margin:20,20,20,20",
        "out_dir_label": "Output dir", "format_label": "Format", "format_keep": "Keep original", "found_n": "Found {n} images", "empty_dir": "Empty",
        "ai_ready": "AI engine loaded.", "ai_not_ready": "AI unavailable ({m}).", "ai_yolo_missing": "Model missing; fallback",
        "result_title": "Result", "result_ok_fail": "OK {ok}, FAIL {fail}", "result_out": "Out: {p}", "result_bak": "Backup: {p}",
        "result_errors": "\n\nErrors:\n", "ai_review_q": "{n} images uncertain. Review now?", "review_remind": "Review", "review_done": "Review finished",
        "review_done_msg": "Manual boxes saved.\nClick [Start] to re-export.", "delete_confirm": "Delete", "delete_ask": "Delete {name}?\nCannot be undone!",
        "delete_err": "Delete failed: {e}", "processing": "Processing...", "extract_need_cv2": "OpenCV not installed", "extract_title": "Draw target to add",
        "extract_ok": "Success", "extract_ok_msg": "Feature extracted! Size: {n}.", "clear_lib_q": "Clear the feature library?", "clear_lib_title": "Confirm",
        "queue_manual": "{n} manual", "queue_global": "global", "queue_prefix": "Queue: ", "apply_all_ok": "Done", "apply_all_msg": "Applied to all images.",
        "no_manual": "No manual boxes yet. Draw one first.", "no_files": "Please choose a folder with images first.", "apply_one_msg": "Applied as global template.",
        "smart_no_box": "No confident detection. Center safe box generated.", "pick_folder_title": "Folder", "pick_out_title": "New output folder", "pick_bak_title": "Backup path",
        "save_preset_title": "Save preset", "save_preset_name": "Name:", "saved_preset": "Saved: {n}", "delete_preset_q": "Delete {n}?",
        "imported_presets": "Imported {n} presets", "exported": "Exported to {p}", "size_hint": "Supports 60%, 70%x50%, 800x600", "prev_orig_tag": "Original",
        "model_combo": "AI Model Combination", "yolo_label": "Detect Model:", "sam_label": "Segment Model:",
        "yolo_n": "Nano", "yolo_s": "Small", "yolo_m": "Medium", "yolo_l": "Large", "sam_mobile": "Mobile", "sam_vit_b": "ViT-B",
        "tag_detect": "Detect Box", "tag_safe": "Safe Box", "tag_crop": "Crop Area", "tag_orig": "[Original]", "tag_manual": "[Manual]", "tag_global": "[Global]",
        "tag_adjust": "[Adjusted]", "tag_ignored": "[Restored]", "tag_box_only": "[Detect Box]",
        "settings_title": "Settings", "remember_config": "Remember last configuration", 
        "clear_manual_after_run": "Clear manual crop queue after processing",
        "auto_load_folder": "Load last folder on startup", "default_backup": "Back up originals by default",
        "settings_tab_general": "General", "settings_tab_defaults": "Defaults", "settings_tab_advanced": "Advanced",
        "settings_theme": "Theme", "theme_light": "☀ Light", "theme_dark": "🌙 Dark",
        "save_apply": "💾 Save & Apply",
        "settings_box_data": "Data & Memory", "settings_box_default": "Processing defaults",
        "default_quality": "Default quality", "default_format": "Default format", "default_workers": "Default workers",
        "restore_default": "Restore defaults", "clear_cache": "Clear preview cache", "cache_cleared": "Preview cache cleared.",
        "reset_ask": "Restore defaults", "reset_confirm_msg": "Clear all remembered settings and restore defaults?\n(Takes effect after restart)",
        "reset_ok": "Settings cleared. Please restart the app manually.", "reset_err": "Error",
        "conflict_title": "Conflict", "conflict_msg": "Multiple cropping methods detected (Text Crop / AI / Manual Queue).\n\nPriority: Manual > AI > Text Crop.\n\nDo you want to continue?",
        "snap_enable": "🧲 Snap"
    },
    "vi": {
        "title": "Trình xử lý hàng loạt ảnh V13 Đa Mô Hình", "subtitle": "Tương tác tối ưu · Chuyển đổi mô hình tự do",
        "tab_basic": "Cơ bản", "tab_crop": "Phương án cắt", "tab_ai": "Hỗ trợ AI",
        "tab_enhance": "Hiệu ứng", "tab_out": "Đầu ra",
        "folder": "Thư mục", "browse": "Duyệt…", "recursive": "Bao gồm thư mục con",
        "final_size": "📌 Kích thước đầu ra đồng nhất toàn cục",
        "final_size_hint": "Nhập ví dụ 800x800 hoặc chọn mặc định. Để trống để giữ nguyên ảnh gốc. AI tự điều chỉnh tỷ lệ và lấp đầy, không cắt chủ thể.",
        "show_result": "👁 Hiển thị kết quả sau xử lý", "show_box_global": "🔲 Hiển thị hộp trên bản xem trước",
        "ai_crop_strategy": "Chiến lược cắt toàn cục:", "strat_tight": "Bao vây tối thiểu", "strat_max": "Tầm nhìn tối đa", "strat_inner": "Cận cảnh trung tâm", "strat_thirds": "Quy tắc một phần ba", "strat_pad": "Đệm đều",
        "rotate": "Xoay / Lật toàn cục", "angle": "Góc", "bg": "Nền", "flip": "Lật",
        "flip_none": "Không", "flip_h": "Ngang", "flip_v": "Dọc", "flip_hv": "Cả hai",
        "scale": "Tỷ lệ thu phóng", "enable": "Bật",
        "scale_hint": "fit:giữ tỷ lệ | cover:cắt lấp đầy | 50%:theo tỷ lệ",
        "auto_contrast": "Tăng độ tương phản tự động (cơ bản)",
        "auto_wb": "Cân bằng trắng tự động",
        "crop_unified": "Cắt thống nhất (văn bản)", "crop_enable": "Bật cắt thống nhất",
        "crop_hint": "Định dạng hỗ trợ: ",
        "crop_manual": "Cắt thủ công", "crop_draw": "✂ Vẽ khung (ảnh hiện tại)",
        "crop_apply_all": "Áp dụng khung cuối cho tất cả", "crop_queue": "Chọn từng ảnh…",
        "crop_clear": "Xóa hàng đợi", "queue_empty": "Hàng đợi trống",
        "presets": "Thư viện phương án", "preset_apply": "Áp dụng", "preset_del": "Xóa",
        "preset_save": "Lưu cài đặt hiện tại", "preset_import": "Nhập", "preset_export": "Xuất",
        "apply_input_ok": "Áp dụng kích thước nhập",
        "ai_enable": "Bật hỗ trợ AI", "ai_engine": "Thuật toán cắt",
        "engine_yolo": "YOLO + SAM", "engine_lib": "Khớp thư viện (ORB)",
        "engine_color": "Phát hiện chênh lệch màu", "engine_contour": "Phát hiện cạnh",
        "engine_grabcut": "Phân đoạn GrabCut", "engine_center": "Hộp an toàn trung tâm",
        "ai_warn": "Lưu ý:\nTính năng AI là thuật toán thị giác truyền thống, hạn chế với nền phức tạp.\nNên ưu tiên chọn khung thủ công.",
        "ai_box_tuning": "Điều chỉnh vùng phát hiện",
        "ai_scale": "Mở rộng/Thu hẹp (%)",
        "ai_offset_x": "Dịch chuyển X (px hoặc %)",
        "ai_offset_y": "Dịch chuyển Y (px hoặc %)",
        "ai_fix_shape": "Cố định tỷ lệ vùng phát hiện",
        "ai_box_shape": "Mục tiêu vùng phát hiện (16:9 hoặc 800x600)",
        "ai_box_shape_hint": "Nhập tỷ lệ (vd: 16:9) hoặc kích thước pixel (vd: 800x600). Khi bật, mỗi hộp phát hiện sẽ bị ép về hình dạng này.",
        "ai_safe_fallback": "Điều chỉnh vùng cắt an toàn",
        "ai_center_size": "Kích thước vùng an toàn:",
        "ai_safe_size_hint": "Hỗ trợ: 60% | 70%x50% | 800x600",
        "ai_ref_crop": "Trích xuất mục tiêu vào thư viện", "ai_ref_btn": "Trích xuất",
        "ai_ref_manage": "Quản lý...", "ai_ref_clear": "Xóa trắng",
        "ai_ref_count": "Đặc trưng thư viện: {n}",
        "ai_review": "Đánh giá thủ công cho kết quả AI không chắc chắn",
        "ai_use_box": "🎯 Hộp phát hiện → tinh chỉnh thủ công",
        "ai_enhance": "Tăng cường chi tiết (HDR)",
        "adjust_title": "Màu sắc và ánh sáng", "brightness": "Độ sáng", "contrast": "Độ tương phản", "saturation": "Độ bão hòa",
        "border_title": "Viền và góc bo tròn", "border_enable": "Bật viền",
        "border_size": "Chiều rộng", "border_color": "Màu sắc",
        "radius_enable": "Bật bo góc", "radius_size": "Bán kính bo góc (px)",
        "watermark_title": "Hình mờ văn bản", "wm_enable": "Bật hình mờ văn bản",
        "wm_text": "Văn bản", "wm_pos": "Vị trí", "wm_size": "Cỡ chữ", "wm_opacity": "Độ mờ",
        "out_location": "Vị trí đầu ra", "out_overwrite": "Ghi đè tệp gốc",
        "out_newdir": "Lưu vào thư mục mới", "backup_enable": "Bật sao lưu", "backup_custom": "Đường dẫn sao lưu",
        "quality_title": "Chất lượng ảnh", "quality_hint": "Chất lượng", "quality_keep": "keep",
        "quality_95": "95 (Rất nét)", "quality_85": "85 (Khuyên dùng)", "quality_75": "75 (Nén)", "quality_60": "60 (Rất nhỏ)",
        "naming": "Đặt tên", "naming_hint": "Ví dụ: {stem}_new",
        "preview": "Xem trước trực tiếp", "start": "Bắt đầu xử lý", "ready": "Sẵn sàng",
        "lang_label": "Ngôn ngữ", "copyright": "© 2024 Chengling.",
        "advanced_opt": "Nâng cao", "workers": "Số luồng", "resample": "Lấy mẫu lại",
        "cancel": "Hủy", "ok": "OK", "reset": "Đặt lại", "all": "Tất cả",
        "refresh": "Làm mới", "get_size": "📋 Lấy kích thước",
        "btn_center": "Căn giữa", "btn_ratio": "Tỷ lệ", "btn_pixel": "Điểm ảnh",
        "btn_pct": "Phần trăm", "btn_margin": "Lề", "btn_margin_title": "Cắt theo lề",
        "margin_top": "Trên", "margin_bottom": "Dưới", "margin_left": "Trái", "margin_right": "Phải",
        "single_edit": "Điều chỉnh ảnh đơn:",
        "btn_rot_l": "↺ Xoay trái", "btn_rot_r": "↻ Xoay phải",
        "btn_flip_h": "⇆ Ngang", "btn_flip_v": "↕ Dọc",
        "btn_reset_img": "Đặt lại ảnh này", "btn_ignore_global": "🚫 Bỏ toàn cục",
        "btn_resume_global": "🔄 Khôi phục toàn cục", "loading_ai": "Đang xử lý...",
        "btn_del_img": "🗑️ Xóa ảnh này", "btn_open_folder": "📁 Mở thư mục",
        "rotate_flip": "Xoay/Lật:",
        "rot_left": "↺ Trái", "rot_right": "↻ Phải", "rot_180": "↕ 180°",
        "flip_h_btn": "⇆ Ngang", "flip_v_btn": "↕ Dọc",
        "preset_label": "Mặc định:", "apply": "Áp dụng", "save_box": "Lưu khung",
        "lock_ratio": "Khóa tỷ lệ", "force_scale": "Buộc phóng đến kích thước",
        "direct_size": "Nhập trực tiếp (WxH):", "apply_size": "Áp dụng kích thước",
        "width_w": "Chiều rộng W", "height_h": "Chiều cao H",
        "center_snap": "Bám dính trung tâm", "ratio_lbl": "Tỷ lệ {r:.2f}",
        "save_size_title": "Lưu kích thước", "save_size_msg": "Kích thước hiện tại: {w}x{h}\nNhập tên:",
        "size_err": "Định dạng kích thước không hợp lệ: {e}\nVui lòng dùng như 800x600",
        "confirm": "Xác nhận", "get_size_msg": "Đã lấy kích thước: {w}x{h}\nCó điền vào [Kích thước đầu ra đồng nhất]?",
        "warn_title": "Cảnh báo", "warn_no_box": "Vui lòng chọn vùng hợp lệ trước", "free": "Tự do",
        "original": "Ảnh gốc",
        "crop_examples": ("Cắt căn giữa: center:800x800\nCắt căn giữa theo tỷ lệ: ratio:16:9\nĐiểm ảnh tuyệt đối: box:100,50,900,650\nPhần trăm: percent:10,10,90,90\nLề: margin:20,20,20,20"),
        "out_dir_label": "Thư mục đầu ra", "format_label": "Định dạng", "format_keep": "Giữ định dạng gốc",
        "found_n": "Tìm thấy {n} ảnh", "empty_dir": "Trống",
        "ai_ready": "Tải công cụ AI thành công, có thể bật trong thuật toán thông minh",
        "ai_not_ready": "AI không khả dụng ({m}), đã tự động hạ cấp xuống thuật toán cục bộ.",
        "ai_yolo_missing": "Mô hình chưa tải, sẽ tự động hạ cấp xuống thư viện/thuật toán chênh lệch màu",
        "result_title": "Kết quả xử lý", "result_ok_fail": "Thành công {ok}, thất bại {fail}",
        "result_out": "Đầu ra: {p}", "result_bak": "Sao lưu: {p}",
        "result_errors": "\n\nLỗi:\n",
        "ai_review_q": "Có {n} ảnh AI không chắc chắn hoặc lệch tâm, đánh giá thủ công ngay?",
        "review_remind": "Nhắc nhở đánh giá", "review_done": "Kết thúc đánh giá",
        "review_done_msg": "Đã lưu khung cắt đánh giá thủ công.\nVui lòng nhấn [Bắt đầu xử lý] để xuất lại các ảnh này.",
        "delete_confirm": "Xác nhận xóa", "delete_ask": "Bạn có chắc muốn xóa ảnh {name}?\nThao tác này không thể hoàn tác!",
        "delete_err": "Xóa thất bại: {e}", "processing": "Đang xử lý...",
        "extract_need_cv2": "Chưa cài đặt opencv, không thể trích xuất đặc trưng.",
        "extract_title": "Chọn vùng mục tiêu để thêm vào thư viện",
        "extract_ok": "Thành công", "extract_ok_msg": "Đã trích xuất đặc trưng mục tiêu! Thư viện hiện có {n} đặc trưng.\nGợi ý: chuyển sang công cụ 'lib' để có hiệu lực.",
        "clear_lib_q": "Bạn có chắc muốn xóa thư viện?", "clear_lib_title": "Xác nhận",
        "queue_manual": "{n} thủ công", "queue_global": "toàn cục", "queue_prefix": "Hàng đợi: ",
        "apply_all_ok": "Hoàn thành", "apply_all_msg": "Đã áp dụng khung chọn thủ công gần nhất cho tất cả ảnh.",
        "no_manual": "Hiện không có bản ghi chọn vùng thủ công, vui lòng vẽ khung trước.",
        "no_files": "Vui lòng chọn thư mục có ảnh trước.",
        "apply_one_msg": "Đã áp dụng khung chọn thủ công này làm mẫu toàn cục cho tất cả ảnh.",
        "smart_no_box": "Không thể nhận diện chính xác, đã tạo hộp an toàn trung tâm.\nVui lòng tinh chỉnh thủ công trong cửa sổ tiếp theo.",
        "pick_folder_title": "Thư mục", "pick_out_title": "Thư mục đầu ra mới", "pick_bak_title": "Đường dẫn sao lưu",
        "save_preset_title": "Lưu phương án", "save_preset_name": "Tên:",
        "saved_preset": "Đã lưu: {n}", "delete_preset_q": "Xóa {n}?",
        "imported_presets": "Đã nhập {n} phương án", "exported": "Đã xuất đến {p}",
        "size_hint": "Hỗ trợ 60%, 70%x50%, 800x600, v.v.",
        "prev_orig_tag": "Ảnh gốc",
        "model_combo": "Kết hợp mô hình AI", "yolo_label": "Mô hình phát hiện (YOLO):", "sam_label": "Mô hình phân đoạn (SAM):",
        "yolo_n": "Cực nhanh, độ chính xác thấp", "yolo_s": "Cân bằng, khuyên dùng", "yolo_m": "Chậm hơn, chính xác cao", "yolo_l": "Rất chậm, cực chính xác",
        "sam_mobile": "Cực nhanh, độ chính xác tốt", "sam_vit_b": "Chậm hơn, cực chính xác",
        "tag_detect": "Hộp phát hiện", "tag_safe": "Hộp an toàn", "tag_crop": "Vùng cắt",
        "tag_orig": "[Ảnh gốc]", "tag_manual": "[Thủ công]", "tag_global": "[Toàn cục]",
        "tag_adjust": "[Tinh chỉnh]", "tag_ignored": "[Đã khôi phục]", "tag_box_only": "[Hộp phát hiện]",
        "settings_title": "Cài đặt", "remember_config": "Ghi nhớ cấu hình trước đó", 
        "clear_manual_after_run": "Tự động xóa hàng đợi cắt thủ công sau khi xử lý",
        "auto_load_folder": "Tự động tải thư mục lần trước", "default_backup": "Sao lưu ảnh gốc mặc định",
        "settings_tab_general": "Chung", "settings_tab_defaults": "Mặc định", "settings_tab_advanced": "Nâng cao",
        "settings_theme": "Giao diện", "theme_light": "☀ Sáng", "theme_dark": "🌙 Tối",
        "save_apply": "💾 Lưu & Áp dụng",
        "settings_box_data": "Dữ liệu & Ghi nhớ", "settings_box_default": "Mặc định xử lý",
        "default_quality": "Chất lượng mặc định", "default_format": "Định dạng mặc định", "default_workers": "Số luồng mặc định",
        "restore_default": "Khôi phục mặc định", "clear_cache": "Xóa bộ nhớ đệm xem trước", "cache_cleared": "Đã xóa bộ nhớ đệm xem trước.",
        "reset_ask": "Khôi phục mặc định", "reset_confirm_msg": "Xóa toàn bộ cấu hình đã ghi nhớ và khôi phục mặc định?\n(Áp dụng sau khi khởi động lại)",
        "reset_ok": "Đã xóa cấu hình. Vui lòng khởi động lại ứng dụng.", "reset_err": "Lỗi",
        "conflict_title": "Xung đột", "conflict_msg": "Phát hiện nhiều phương pháp cắt (Cắt văn bản / AI / Hàng đợi thủ công).\n\nƯu tiên: Thủ công > AI > Cắt văn bản.\n\nBạn có muốn tiếp tục không?",
        "snap_enable": "🧲 Bám dính"
    }
}

LOADED_FEATURE_LIB = []

_EXTRA_LANG = {
    "zh": {
        "out_dir_empty": "请先选择输出目录",
        "out_dir_fail": "输出目录无法创建",
        "out_same_as_src": "输出目录不能与源目录相同，否则会覆盖原图。请换一个目录。",
        "cancel_btn": "停止",
        "cancelled": "已取消",
        "cancel_ask": "确定停止当前批处理？已处理完成的文件会保留。",
        "eta": "剩余约 {s}",
        "fmt_conv_note": "（格式已转换，原文件保留）",
        "result_cancel": "已停止：成功 {ok}，失败 {fail}，未处理 {skip}",
    },
    "en": {
        "out_dir_empty": "Please choose an output folder first",
        "out_dir_fail": "Cannot create the output folder",
        "out_same_as_src": "The output folder must differ from the source folder, otherwise originals get overwritten.",
        "cancel_btn": "Stop",
        "cancelled": "Cancelled",
        "cancel_ask": "Stop the current batch? Finished files are kept.",
        "eta": "about {s} left",
        "fmt_conv_note": " (format converted, original kept)",
        "result_cancel": "Stopped: ok {ok}, failed {fail}, skipped {skip}",
    },
    "vi": {
        "out_dir_empty": "Vui lòng chọn thư mục đầu ra trước",
        "out_dir_fail": "Không thể tạo thư mục đầu ra",
        "out_same_as_src": "Thư mục đầu ra phải khác thư mục nguồn, nếu không sẽ ghi đè ảnh gốc.",
        "cancel_btn": "Dừng",
        "cancelled": "Đã hủy",
        "cancel_ask": "Dừng lô hiện tại? Các tệp đã xong vẫn được giữ.",
        "eta": "còn khoảng {s}",
        "fmt_conv_note": " (đã chuyển định dạng, giữ tệp gốc)",
        "result_cancel": "Đã dừng: ok {ok}, lỗi {fail}, bỏ qua {skip}",
    },
}
for _code, _extra in _EXTRA_LANG.items():
    LANG.setdefault(_code, {}).update(_extra)

_EXTRA_LANG_AI = {
    "zh": {"ai_loading": "⏳ 正在加载 AI 模型，请稍候…"},
    "en": {"ai_loading": "⏳ Loading AI models, please wait…"},
    "vi": {"ai_loading": "⏳ Đang tải mô hình AI, vui lòng chờ…"},
}
for _code, _extra in _EXTRA_LANG_AI.items():
    LANG.setdefault(_code, {}).update(_extra)


def extract_real_filename(display_name):
    m = re.search(r'([\w\-\.]+\.(pth|pt))', display_name)
    return m.group(1) if m else display_name

def _app_dir() -> Path:
    if getattr(sys, "frozen", False): return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent

def parse_size(s):
    m = re.fullmatch(r"\s*(\d+)\s*[xX×,]\s*(\d+)\s*", s)
    if not m: raise ValueError(f"Invalid size: {s}")
    return int(m.group(1)), int(m.group(2))

def parse_ratio(s):
    m = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*[:xX/]\s*(\d+(?:\.\d+)?)\s*", s)
    if not m: raise ValueError(f"Invalid ratio: {s}")
    return float(m.group(1)), float(m.group(2))

_FORMAT_EXT = {"JPEG": ".jpg", "JPG": ".jpg", "PNG": ".png", "WEBP": ".webp",
               "BMP": ".bmp", "TIFF": ".tif", "TIF": ".tif"}


def suffix_for_format(fmt, fallback=""):
    """目标格式对应的文件扩展名；未指定格式时保留原扩展名。"""
    if not fmt:
        return fallback
    return _FORMAT_EXT.get(str(fmt).upper(), fallback)


class BatchCancelled(Exception):
    """用户中途停止批处理。"""


def clamp_box(box, w, h):
    x1, y1, x2, y2 = box
    x1, x2 = sorted((max(0, min(w, x1)), max(0, min(w, x2))))
    y1, y2 = sorted((max(0, min(h, y1)), max(0, min(h, y2))))
    if x2 - x1 < 1 or y2 - y1 < 1: raise ValueError("Empty crop box")
    return int(x1), int(y1), int(x2), int(y2)

def crop_box_from_spec(img, spec):
    w, h = img.size
    kind, _, arg = spec.strip().partition(":")
    kind, arg = kind.strip().lower(), arg.strip()
    if kind == "center":
        cw, ch = parse_size(arg)
        cw, ch = min(cw, w), min(ch, h)
        return (w - cw) // 2, (h - ch) // 2, (w - cw) // 2 + cw, (h - ch) // 2 + ch
    if kind == "ratio":
        rw, rh = parse_ratio(arg)
        target = rw / rh
        if w / h > target: nw, nh = int(round(h * target)), h
        else: nw, nh = w, int(round(w / target))
        nw, nh = max(1, min(nw, w)), max(1, min(nh, h))
        return (w - nw) // 2, (h - nh) // 2, (w - nw) // 2 + nw, (h - nh) // 2 + nh
    if kind == "box":
        nums = [float(x) for x in re.split(r"[,\s]+", arg) if x]
        return clamp_box([int(round(v)) for v in nums], w, h)
    if kind in ("percent", "pct", "%"):
        nums = [float(x) for x in re.split(r"[,\s]+", arg) if x]
        return clamp_box([int(w * nums[0] / 100), int(h * nums[1] / 100),
                          int(w * nums[2] / 100), int(h * nums[3] / 100)], w, h)
    if kind == "margin":
        nums = [float(x) for x in re.split(r"[,\s]+", arg) if x]
        if len(nums) == 1: return clamp_box([int(nums[0]), int(nums[0]), w - int(nums[0]), h - int(nums[0])], w, h)
        elif len(nums) == 2: return clamp_box([int(nums[1]), int(nums[0]), w - int(nums[1]), h - int(nums[0])], w, h)
        elif len(nums) == 4: return clamp_box([int(nums[2]), int(nums[0]), w - int(nums[3]), h - int(nums[1])], w, h)
        else: raise ValueError("margin format")
    raise ValueError(f"Unknown crop kind: {kind}")

def apply_crop(img, spec):
    if not spec: return img
    return img.crop(crop_box_from_spec(img, spec))

def apply_scale(img, spec, resample):
    spec = spec.strip()
    if not spec: return img
    if re.fullmatch(r"\d+", spec) and int(spec) > 10: spec = f"{spec}%"
    if re.fullmatch(r"\d+(\.\d+)?%", spec):
        f = float(spec.replace("%", "")) / 100
        w, h = img.size
        return img.resize((max(1, round(w * f)), max(1, round(h * f))), resample)
    if spec.lower().startswith("longedge:"):
        n = int(spec.split(":")[1]); w, h = img.size
        if max(w, h) <= n: return img
        f = n / max(w, h)
        return img.resize((max(1, round(w * f)), max(1, round(h * f))), resample)
    if spec.lower().startswith("shortedge:"):
        n = int(spec.split(":")[1]); w, h = img.size
        f = n / min(w, h)
        return img.resize((max(1, round(w * f)), max(1, round(h * f))), resample)
    if spec.lower().startswith("fit:"):
        out = img.copy(); out.thumbnail(parse_size(spec.split(":")[1]), resample); return out
    if spec.lower().startswith("cover:"):
        return ImageOps.fit(img, parse_size(spec.split(":")[1]), method=resample)
    if re.fullmatch(r"\d+(\.\d+)?", spec):
        f = float(spec); w, h = img.size
        return img.resize((max(1, round(w * f)), max(1, round(h * f))), resample)
    tw, th = parse_size(spec)
    return img.resize((tw, th), resample)

def load_feature_lib():
    global LOADED_FEATURE_LIB
    LOADED_FEATURE_LIB.clear()
    if not FEATURE_LIB_FILE.exists(): return
    try:
        data = json.loads(FEATURE_LIB_FILE.read_text(encoding="utf-8"))
        for item in data:
            des = None
            if item.get("des") and HAS_CV2:
                try: des = np.array(item["des"], dtype=np.uint8)
                except Exception: des = None
            LOADED_FEATURE_LIB.append({
                "name": item.get("name", "unknown"),
                "mask_data": item.get("mask_data", ""),
                "des": des,
                "width": item.get("width", 100),
                "height": item.get("height", 100),
                "thumb": item.get("thumb", ""),
            })
    except Exception as e:
        print("Load feature lib error:", e)

def init_ai(yolo_name="yolov8s.pt", sam_name="mobile_sam.pt"):
    global HAS_YOLO_SAM, YOLO_MODEL, SAM_PREDICTOR, CURRENT_YOLO_NAME, CURRENT_SAM_NAME
    global HAS_ULTRALYTICS_SAM, HAS_SEGMENT_ANYTHING_SAM

    # 彻底禁用 AI（不 import torch）：设环境变量 IMGPROC_NO_AI=1 即可，老机器/精简版可用
    if os.environ.get("IMGPROC_NO_AI", "").strip() in ("1", "true", "yes", "on"):
        return False, "AI 已被环境变量 IMGPROC_NO_AI 禁用"
    
    real_yolo = extract_real_filename(yolo_name)
    real_sam = extract_real_filename(sam_name)
    
    if HAS_YOLO_SAM and CURRENT_YOLO_NAME == real_yolo and CURRENT_SAM_NAME == real_sam:
        return True, "AI ready"

    try:
        import torch
        from ultralytics import YOLO
        
        script_dir = _app_dir()
        yolo_path = script_dir / real_yolo
        sam_path = script_dir / real_sam

        if not yolo_path.exists():
            return False, f"找不到检测模型: {real_yolo}"
        if not sam_path.exists():
            return False, f"找不到分割模型: {real_sam}"

        YOLO_MODEL = YOLO(str(yolo_path))
        
        if real_sam.endswith(".pth"):
            from segment_anything import sam_model_registry, SamPredictor
            device = "cuda" if torch.cuda.is_available() else "cpu"
            sam = sam_model_registry["vit_b"](checkpoint=str(sam_path))
            sam.to(device=device)
            SAM_PREDICTOR = SamPredictor(sam)
            HAS_SEGMENT_ANYTHING_SAM = True
            HAS_ULTRALYTICS_SAM = False
        else:
            from ultralytics import SAM
            SAM_PREDICTOR = SAM(str(sam_path))
            HAS_ULTRALYTICS_SAM = True
            HAS_SEGMENT_ANYTHING_SAM = False
        
        HAS_YOLO_SAM = True
        CURRENT_YOLO_NAME = real_yolo
        CURRENT_SAM_NAME = real_sam
        return True, "AI Ready"
    except Exception as e:
        return False, f"环境缺少依赖 ({type(e).__name__})"

def _get_yolo_sam_box(img):
    if not HAS_YOLO_SAM: return None, "none", 0.0
    try:
        rgb = np.array(img.convert("RGB"))
        bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
        
        results = YOLO_MODEL(bgr, verbose=False)
        boxes = results[0].boxes
        if len(boxes) == 0: return None, "none", 0.0

        best_box = boxes[0].xyxy[0].cpu().numpy()
        
        if HAS_ULTRALYTICS_SAM:
            sam_results = SAM_PREDICTOR(rgb, bboxes=best_box[None, :].tolist(), verbose=False)
            if sam_results[0].masks is None or len(sam_results[0].masks.data) == 0:
                 return tuple(map(int, best_box)), "yolo_only", 0.8
            mask = sam_results[0].masks.data[0].cpu().numpy()
        else:
            SAM_PREDICTOR.set_image(rgb)
            masks, scores, _ = SAM_PREDICTOR.predict(box=best_box[None, :], multimask_output=False)
            mask = masks[0]
            
        y_idx, x_idx = np.where(mask)
        if len(x_idx) == 0: return None, "none", 0.0
        
        x1, x2 = int(x_idx.min()), int(x_idx.max())
        y1, y2 = int(y_idx.min()), int(y_idx.max())
        
        pad_x = int((x2 - x1) * 0.03)
        pad_y = int((y2 - y1) * 0.03)
        return (max(0, x1 - pad_x), max(0, y1 - pad_y),
                min(img.width, x2 + pad_x), min(img.height, y2 + pad_y)), "ai_success", 0.95
    except Exception as e:
        print(f"YOLO+SAM 失败: {e}")
        return None, "error", 0.0

def _get_feature_match_box(img):
    if not HAS_CV2 or not LOADED_FEATURE_LIB: return None, "none", 0.0
    try:
        cv_img = cv2.cvtColor(np.array(img.convert("RGB")), cv2.COLOR_RGB2BGR)
        gray = cv2.cvtColor(cv_img, cv2.COLOR_BGR2GRAY)
        H, W = gray.shape
        min_area = W * H * 0.02

        best = None; best_score = 0.0
        for feat in LOADED_FEATURE_LIB:
            thumb_b64 = feat.get("thumb", "")
            if not thumb_b64: continue
            try: tmpl_pil = Image.open(io.BytesIO(base64.b64decode(thumb_b64))).convert("RGB")
            except Exception: continue
            tmpl = cv2.cvtColor(np.array(tmpl_pil), cv2.COLOR_RGB2BGR)
            tmpl_gray = cv2.cvtColor(tmpl, cv2.COLOR_BGR2GRAY)

            if tmpl_gray.shape[0] < 20 or tmpl_gray.shape[1] < 20: continue

            for scale in (0.3, 0.5, 0.7, 1.0, 1.3, 1.6, 2.0):
                th = int(tmpl_gray.shape[0] * scale)
                tw = int(tmpl_gray.shape[1] * scale)
                if th < 12 or tw < 12 or th >= H or tw >= W: continue
                if th * tw < min_area: continue
                t = cv2.resize(tmpl_gray, (tw, th))
                res = cv2.matchTemplate(gray, t, cv2.TM_CCOEFF_NORMED)
                _, max_val, _, max_loc = cv2.minMaxLoc(res)
                if max_val > best_score:
                    best_score = float(max_val)
                    x, y = max_loc
                    best = (x, y, x + tw, y + th)

        if best and best_score >= 0.45:
            x1, y1, x2, y2 = best
            x1, y1 = max(0, x1), max(0, y1)
            x2, y2 = min(W, x2), min(H, y2)
            return (x1, y1, x2, y2), "lib_match", min(0.6 + best_score / 2.5, 0.95)
        return None, "none", 0.0
    except Exception:
        return None, "error", 0.0

def _get_color_diff_box(img):
    if not HAS_CV2: return None, "none", 0.0
    try:
        orig_w, orig_h = img.size
        scale = min(1.0, 500.0 / max(orig_w, orig_h))
        w_small, h_small = int(orig_w * scale), int(orig_h * scale)

        cv_img = cv2.cvtColor(np.array(img.convert("RGB")), cv2.COLOR_RGB2BGR)
        small = cv2.resize(cv_img, (w_small, h_small), interpolation=cv2.INTER_AREA)
        small = cv2.GaussianBlur(small, (31, 31), 0)

        edge = max(3, int(min(w_small, h_small) * 0.05))
        border = np.concatenate([
            small[:edge, :].reshape(-1, 3), small[-edge:, :].reshape(-1, 3),
            small[:, :edge].reshape(-1, 3), small[:, -edge:].reshape(-1, 3)
        ])
        bg_color_bgr = np.median(border, axis=0).astype(np.uint8)

        lab = cv2.cvtColor(small, cv2.COLOR_BGR2LAB)
        bg_lab = cv2.cvtColor(np.uint8([[bg_color_bgr]]), cv2.COLOR_BGR2LAB)[0][0]
        diff = np.linalg.norm(lab.astype(float) - bg_lab.astype(float), axis=2)
        diff = np.clip(diff, 0, 255).astype(np.uint8)

        _, mask = cv2.threshold(diff, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((7, 7), np.uint8))
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((21, 21), np.uint8))

        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if not contours: return None, "none", 0.0

        valid_pts = []
        for c in contours:
            if cv2.contourArea(c) > w_small * h_small * 0.005:
                valid_pts.extend(c.reshape(-1, 2))

        if not valid_pts: return None, "none", 0.0

        pts = np.array(valid_pts)
        x1, y1 = pts.min(axis=0); x2, y2 = pts.max(axis=0)

        x1, y1 = int(x1 / scale), int(y1 / scale)
        x2, y2 = int(x2 / scale), int(y2 / scale)

        pad_x, pad_y = int((x2 - x1) * 0.05), int((y2 - y1) * 0.05)
        x1, y1 = max(0, x1 - pad_x), max(0, y1 - pad_y)
        x2, y2 = min(orig_w, x2 + pad_x), min(orig_h, y2 + pad_y)

        return (x1, y1, x2, y2), "color_success", 0.85
    except Exception:
        return None, "error", 0.0

def _get_contour_box(img):
    if not HAS_CV2: return None, "none", 0.0
    try:
        orig_w, orig_h = img.size
        scale = min(1.0, 500.0 / max(orig_w, orig_h))
        w_small, h_small = int(orig_w * scale), int(orig_h * scale)

        cv_img = cv2.cvtColor(np.array(img.convert("RGB")), cv2.COLOR_RGB2BGR)
        small = cv2.resize(cv_img, (w_small, h_small), interpolation=cv2.INTER_AREA)
        small = cv2.GaussianBlur(small, (21, 21), 0)

        gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
        edges = cv2.Canny(gray, 30, 90)

        k_close = cv2.getStructuringElement(cv2.MORPH_RECT, (15, 15))
        closed = cv2.morphologyEx(edges, cv2.MORPH_CLOSE, k_close)
        k_open = cv2.getStructuringElement(cv2.MORPH_RECT, (9, 9))
        closed = cv2.morphologyEx(closed, cv2.MORPH_OPEN, k_open)

        contours, _ = cv2.findContours(closed, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if not contours: return None, "none", 0.0

        valid_pts = []
        for c in contours:
            if cv2.contourArea(c) > w_small * h_small * 0.003:
                valid_pts.extend(c.reshape(-1, 2))

        if not valid_pts: return None, "none", 0.0

        pts = np.array(valid_pts)
        x1, y1 = pts.min(axis=0); x2, y2 = pts.max(axis=0)

        x1, y1 = int(x1 / scale), int(y1 / scale)
        x2, y2 = int(x2 / scale), int(y2 / scale)

        pad_x, pad_y = int((x2 - x1) * 0.05), int((y2 - y1) * 0.05)
        x1, y1 = max(0, x1 - pad_x), max(0, y1 - pad_y)
        x2, y2 = min(orig_w, x2 + pad_x), min(orig_h, y2 + pad_y)

        return (x1, y1, x2, y2), "contour_success", 0.8
    except Exception:
        return None, "error", 0.0

def _get_grabcut_box(img):
    if not HAS_CV2: return None, "none", 0.0
    try:
        orig_w, orig_h = img.size
        scale = min(1.0, 500.0 / max(orig_w, orig_h))
        w_small, h_small = int(orig_w * scale), int(orig_h * scale)

        cv_img = cv2.cvtColor(np.array(img.convert("RGB")), cv2.COLOR_RGB2BGR)
        small = cv2.resize(cv_img, (w_small, h_small), interpolation=cv2.INTER_AREA)

        mask = np.zeros(small.shape[:2], np.uint8)
        bgdModel = np.zeros((1, 65), np.float64)
        fgdModel = np.zeros((1, 65), np.float64)

        rect = (int(w_small * 0.05), int(h_small * 0.05), int(w_small * 0.9), int(h_small * 0.9))
        cv2.grabCut(small, mask, rect, bgdModel, fgdModel, 5, cv2.GC_INIT_WITH_RECT)
        mask2 = np.where((mask == 2) | (mask == 0), 0, 1).astype('uint8')

        contours, _ = cv2.findContours(mask2, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if not contours: return None, "none", 0.0

        valid_pts = []
        for c in contours:
            if cv2.contourArea(c) > w_small * h_small * 0.02:
                valid_pts.extend(c.reshape(-1, 2))

        if not valid_pts: return None, "none", 0.0

        pts = np.array(valid_pts)
        x1, y1 = pts.min(axis=0); x2, y2 = pts.max(axis=0)

        x1, y1 = int(x1 / scale), int(y1 / scale)
        x2, y2 = int(x2 / scale), int(y2 / scale)

        pad_x, pad_y = int((x2 - x1) * 0.05), int((y2 - y1) * 0.05)
        x1, y1 = max(0, x1 - pad_x), max(0, y1 - pad_y)
        x2, y2 = min(orig_w, x2 + pad_x), min(orig_h, y2 + pad_y)

        return (x1, y1, x2, y2), "grabcut_success", 0.75
    except Exception:
        return None, "error", 0.0

def get_smart_box(img, engine):
    if engine == "lib": return _get_feature_match_box(img)
    if engine == "yolo":
        box, status, conf = _get_yolo_sam_box(img)
        if box is None: box, status, conf = _get_feature_match_box(img)
        if box is None: box, status, conf = _get_color_diff_box(img)
        return box, status, conf
    if engine == "color": return _get_color_diff_box(img)
    if engine == "contour": return _get_contour_box(img)
    if engine == "grabcut": return _get_grabcut_box(img)
    return None, "none", 0.0

def parse_center_size(spec: str, W: int, H: int):
    spec = (spec or "").strip()
    if not spec:
        return max(1, int(W * 0.6)), max(1, int(H * 0.6))
    m = re.fullmatch(r"(\d+(?:\.\d+)?)\s*%\s*[xX×]\s*(\d+(?:\.\d+)?)\s*%", spec)
    if m:
        return (max(1, int(W * float(m.group(1)) / 100)),
                max(1, int(H * float(m.group(2)) / 100)))
    m = re.fullmatch(r"(\d+(?:\.\d+)?)\s*%", spec)
    if m:
        p = float(m.group(1)) / 100
        return max(1, int(W * p)), max(1, int(H * p))
    try:
        tw, th = parse_size(spec)
        return min(tw, W), min(th, H)
    except Exception:
        return max(1, int(W * 0.6)), max(1, int(H * 0.6))

def reshape_box(box, spec: str, W: int, H: int):
    spec = (spec or "").strip()
    if not spec:
        return box
    x1, y1, x2, y2 = box
    cx, cy = (x1 + x2) / 2.0, (y1 + y2) / 2.0
    bw, bh = float(x2 - x1), float(y2 - y1)
    try:
        if re.search(r"[:/]", spec):
            rw, rh = parse_ratio(spec)
            target_ratio = rw / rh
            if bw / max(bh, 1e-6) > target_ratio:
                bw = bh * target_ratio
            else:
                bh = bw / target_ratio
        else:
            bw, bh = map(float, parse_size(spec))
    except Exception:
        return box
    if bw > W:
        bh *= W / bw; bw = W
    if bh > H:
        bw *= H / bh; bh = H
    nx1, ny1 = cx - bw / 2.0, cy - bh / 2.0
    nx2, ny2 = nx1 + bw, ny1 + bh
    if nx1 < 0: nx2 -= nx1; nx1 = 0
    if ny1 < 0: ny2 -= ny1; ny1 = 0
    if nx2 > W: nx1 -= (nx2 - W); nx2 = W
    if ny2 > H: ny1 -= (ny2 - H); ny2 = H
    return (max(0, int(nx1)), max(0, int(ny1)), min(W, int(nx2)), min(H, int(ny2)))

def apply_smart_crop(img, engine, scale_pct=0.0, center_size="", offset_x="", offset_y="", show_box=False,
                     fix_detect_shape=False, detect_shape="", global_out_size="", crop_strategy="tight", L=None):
    if L is None: L = {}
    box, status, conf = get_smart_box(img, engine)
    w, h = img.size

    if box is None:
        bw, bh = parse_center_size(center_size, w, h)
        cx, cy = w // 2, h // 2
        box = (cx - bw // 2, cy - bh // 2, cx + bw // 2, cy + bh // 2)
        status = "center_fallback"

    if fix_detect_shape and detect_shape and detect_shape.strip():
        box = reshape_box(box, detect_shape, w, h)

    if scale_pct != 0:
        x1, y1, x2, y2 = box
        bw, bh = x2 - x1, y2 - y1
        cx, cy = x1 + bw / 2, y1 + bh / 2
        nw, nh = bw * (1 + scale_pct / 100), bh * (1 + scale_pct / 100)
        box = (cx - nw / 2, cy - nh / 2, cx + nw / 2, cy + nh / 2)

    if offset_x and offset_x.strip():
        try:
            ox = int(w * float(offset_x.replace("%", "")) / 100) if "%" in offset_x else int(offset_x)
            box = (box[0] + ox, box[1], box[2] + ox, box[3])
        except Exception: pass

    if offset_y and offset_y.strip():
        try:
            oy = int(h * float(offset_y.replace("%", "")) / 100) if "%" in offset_y else int(offset_y)
            box = (box[0], box[1] + oy, box[2], box[3] + oy)
        except Exception: pass

    x1, y1, x2, y2 = box
    x1 = max(0, min(w, x1)); x2 = max(0, min(w, x2))
    y1 = max(0, min(h, y1)); y2 = max(0, min(h, y2))
    if x2 - x1 < 1 or y2 - y1 < 1:
        box = (w // 4, h // 4, w * 3 // 4, h * 3 // 4)
    else:
        box = (int(x1), int(y1), int(x2), int(y2))

    crop_box = box
    target_size = None
    if global_out_size and global_out_size.lower() not in ("", "原图", "original", "ảnh gốc", "Ảnh gốc"):
        try:
            target_size = parse_size(global_out_size)
        except Exception:
            pass

    if target_size:
        tw, th = target_size
        target_ratio = tw / th
        bw, bh = box[2] - box[0], box[3] - box[1]
        bcx, bcy = (box[0] + box[2]) / 2.0, (box[1] + box[3]) / 2.0
        
        if crop_strategy == "max":
            max_w = float(w)
            max_h = float(h)
            if max_w / max_h > target_ratio: max_w = max_h * target_ratio
            else: max_h = max_w / target_ratio
            cw, ch = max_w, max_h
        elif crop_strategy == "inner":
            if bw / max(bh, 1e-6) > target_ratio:
                ch = bh; cw = ch * target_ratio
            else:
                cw = bw; ch = cw / target_ratio
        elif crop_strategy == "pad":
            pad_pct = 0.2
            cw = bw * (1 + pad_pct * 2); ch = bh * (1 + pad_pct * 2)
            if cw / max(ch, 1e-6) > target_ratio: ch = cw / target_ratio
            else: cw = ch * target_ratio
        elif crop_strategy == "thirds":
            if bw / max(bh, 1e-6) > target_ratio: cw = bw; ch = cw / target_ratio
            else: ch = bh; cw = ch * target_ratio
            cw *= 1.5; ch *= 1.5
        else: # tight
            if abs(bw / max(bh, 1e-6) - target_ratio) < 0.01: cw, ch = bw, bh
            elif bw / max(bh, 1e-6) > target_ratio: cw = bw; ch = cw / target_ratio
            else: ch = bh; cw = ch * target_ratio
                
        cx1 = bcx - cw / 2.0; cy1 = bcy - ch / 2.0
        if crop_strategy == "thirds":
            cx1 = bcx - cw / 3.0; cy1 = bcy - ch * 2.0 / 3.0
        cx2 = cx1 + cw; cy2 = cy1 + ch
        if cx1 < 0: cx2 -= cx1; cx1 = 0
        if cy1 < 0: cy2 -= cy1; cy1 = 0
        if cx2 > w: cx1 -= (cx2 - w); cx2 = w
        if cy2 > h: cy1 -= (cy2 - h); cy2 = h
        i_cw = int(round(cw)); i_ch = int(round(i_cw / target_ratio))
        if i_ch > h: i_ch = int(round(ch)); i_cw = int(round(i_ch * target_ratio))
        cx1 = int(round(cx1)); cy1 = int(round(cy1)); cx2 = cx1 + i_cw; cy2 = cy1 + i_ch
        if cx2 > w: cx1 -= (cx2 - w); cx2 = w
        if cy2 > h: cy1 -= (cy2 - h); cy2 = h
        crop_box = (max(0, cx1), max(0, cy1), min(w, cx2), min(h, cy2))

    if show_box:
        return img, status, conf, box, crop_box
        
    return img.crop(crop_box), status, conf, box, crop_box

def apply_ai_enhance(img):
    if not HAS_CV2: return img
    try:
        cv_img = cv2.cvtColor(np.array(img.convert("RGB")), cv2.COLOR_RGB2BGR)
        enhanced = cv2.detailEnhance(cv_img, sigma_s=10, sigma_r=0.15)
        return Image.fromarray(cv2.cvtColor(enhanced, cv2.COLOR_BGR2RGB))
    except Exception:
        return img

def apply_border(img, width, color):
    if width <= 0: return img
    try: c = ImageColor.getrgb(color)
    except ValueError: c = (255, 255, 255)
    if img.mode in ("RGBA", "LA"): c = c + (255,) if len(c) == 3 else c
    return ImageOps.expand(img, border=width, fill=c)

def apply_rounded_corners(img, radius):
    if radius <= 0: return img
    orig_mode = img.mode
    img = img.convert("RGBA")
    w, h = img.size
    mask = Image.new("L", (w, h), 0)
    draw = ImageDraw.Draw(mask)
    draw.rounded_rectangle((0, 0, w, h), radius=radius, fill=255)
    out = Image.new("RGBA", (w, h), (255, 255, 255, 0))
    out.paste(img, (0, 0), mask)
    return out.convert("RGB") if orig_mode in ("RGB", "L", "P") else out

def apply_auto_wb(img):
    if not HAS_CV2: return img
    try:
        cv_img = cv2.cvtColor(np.array(img.convert("RGB")), cv2.COLOR_RGB2BGR)
        result = cv2.cvtColor(cv_img, cv2.COLOR_BGR2LAB)
        avg = np.average(result[:, :, 0])
        result[:, :, 0] = np.clip((result[:, :, 0] - avg) * 1.1 + avg, 0, 255)
        result = cv2.cvtColor(result, cv2.COLOR_LAB2BGR)
        return Image.fromarray(cv2.cvtColor(result, cv2.COLOR_BGR2RGB))
    except Exception:
        return img

def get_font(size):
    try:
        if sys.platform == "win32": return ImageFont.truetype("msyh.ttc", size)
        elif sys.platform == "darwin": return ImageFont.truetype("Arial.ttf", size)
        else: return ImageFont.truetype("DejaVuSans.ttf", size)
    except Exception:
        return ImageFont.load_default()

def apply_watermark(img, text, pos, size, opacity):
    if not text or not text.strip(): return img
    orig_mode = img.mode
    base = img.convert("RGBA")
    txt_layer = Image.new("RGBA", base.size, (255, 255, 255, 0))
    draw = ImageDraw.Draw(txt_layer)
    font = get_font(size)
    bbox = draw.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    W, H = base.size
    margin = int(size * 0.5)
    if pos == "top-left": x, y = margin, margin
    elif pos == "top-right": x, y = W - tw - margin, margin
    elif pos == "bottom-left": x, y = margin, H - th - margin
    elif pos == "center": x, y = (W - tw) // 2, (H - th) // 2
    else: x, y = W - tw - margin, H - th - margin
    draw.text((x + 1, y + 1), text, font=font, fill=(0, 0, 0, opacity))
    draw.text((x, y), text, font=font, fill=(255, 255, 255, opacity))
    out = Image.alpha_composite(base, txt_layer)
    return out.convert("RGB") if orig_mode in ("RGB", "L", "P") else out

def transform(img, params, resample=None, show_box=False, idx=0, orig_name=""):
    if resample is None:
        resample = _RESAMPLE.get(params.get("resample", "lanczos"), _RS.LANCZOS)

    if params.get("rotate"):
        fill = (0, 0, 0, 0) if params.get("fill") == "transparent" and img.mode in ("RGBA", "LA") else (255, 255, 255)
        img = img.rotate(-float(params["rotate"]), expand=True, resample=resample, fillcolor=fill)
    if params.get("flip"):
        m = params["flip"]
        if "h" in m: img = ImageOps.mirror(img)
        if "v" in m: img = ImageOps.flip(img)

    crop_status, conf = "none", 0.0
    box_to_draw = None
    crop_box_to_draw = None
    L = params.get("_L", {})

    if params.get("ai_smart_crop"):
        result_img, crop_status, conf, box_to_draw, crop_box_to_draw = apply_smart_crop(
            img, params.get("ai_engine", "color"), params.get("ai_scale", 0.0),
            params.get("ai_center_size", ""), params.get("ai_offset_x", ""), params.get("ai_offset_y", ""),
            show_box=show_box, fix_detect_shape=params.get("ai_fix_shape", False),
            detect_shape=params.get("ai_box_shape", ""), global_out_size=params.get("out_size", ""),
            crop_strategy=params.get("ai_crop_strategy", "tight"), L=L)
        img = result_img
    elif params.get("crop"):
        try:
            cbox = crop_box_from_spec(img, params["crop"])
            if show_box:
                box_to_draw = cbox
                crop_box_to_draw = cbox
                crop_status = "text_crop"
            else:
                img = img.crop(cbox)
        except Exception: pass

    if show_box:
        if box_to_draw:
            draw = ImageDraw.Draw(img)
            line_width = max(3, min(img.width, img.height) // 200)
            
            if crop_status == "text_crop":
                cx1, cy1, cx2, cy2 = map(int, crop_box_to_draw)
                draw.rectangle([cx1, cy1, cx2, cy2], outline="#8b5cf6", width=line_width)
                c_text = L.get("tag_crop", "裁切区")
                font = get_font(max(20, min(img.width, img.height) // 30))
                c_bbox = draw.textbbox((cx1, cy2), c_text, font=font)
                ctx = max(0, min(img.width - (c_bbox[2] - c_bbox[0]), cx1))
                cty = max(0, min(img.height - (c_bbox[3] - c_bbox[1]), cy2 + 5))
                draw.rectangle([ctx - 5, cty - 5, ctx + (c_bbox[2] - c_bbox[0]) + 5, cty + (c_bbox[3] - c_bbox[1]) + 5], fill="#8b5cf6")
                draw.text((ctx, cty), c_text, font=font, fill="#ffffff")
            else:
                is_fallback = (crop_status == "center_fallback")
                box_color = "#eab308" if is_fallback else "#ef4444"
                box_text = L.get("tag_safe", "安全框") if is_fallback else L.get("tag_detect", "检测框")

                x1, y1, x2, y2 = map(int, box_to_draw)
                x1, y1 = max(0, x1), max(0, y1)
                x2, y2 = min(img.width, x2), min(img.height, y2)
                
                draw.rectangle([x1, y1, x2, y2], outline=box_color, width=line_width)
                
                font = get_font(max(20, min(img.width, img.height) // 30))
                bbox = draw.textbbox((x1, y1), box_text, font=font)
                tx = max(0, min(img.width - (bbox[2] - bbox[0]), x1))
                ty = max(0, min(img.height - (bbox[3] - bbox[1]), y1))
                draw.rectangle([tx - 5, ty - 5, tx + (bbox[2] - bbox[0]) + 5, ty + (bbox[3] - bbox[1]) + 5], fill=box_color)
                draw.text((tx, ty), box_text, font=font, fill="#ffffff")

                if crop_box_to_draw:
                    cx1, cy1, cx2, cy2 = map(int, crop_box_to_draw)
                    cx1, cy1 = max(0, cx1), max(0, cy1)
                    cx2, cy2 = min(img.width, cx2), min(img.height, cy2)
                    if cx1 != x1 or cy1 != y1 or cx2 != x2 or cy2 != y2:
                        draw.rectangle([cx1, cy1, cx2, cy2], outline="#8b5cf6", width=line_width)
                        c_text = L.get("tag_crop", "裁切区")
                        c_bbox = draw.textbbox((cx1, cy2), c_text, font=font)
                        ctx = max(0, min(img.width - (c_bbox[2] - c_bbox[0]), cx1))
                        cty = max(0, min(img.height - (c_bbox[3] - c_bbox[1]), cy2 + 5))
                        draw.rectangle([ctx - 5, cty - 5, ctx + (c_bbox[2] - c_bbox[0]) + 5, cty + (c_bbox[3] - c_bbox[1]) + 5], fill="#8b5cf6")
                        draw.text((ctx, cty), c_text, font=font, fill="#ffffff")

        return img, crop_status, conf

    if params.get("scale"):
        img = apply_scale(img, params["scale"], resample)

    b = params.get("brightness", 1.0)
    c = params.get("contrast", 1.0)
    s = params.get("saturation", 1.0)
    if b != 1.0 or c != 1.0 or s != 1.0:
        alpha = None
        if img.mode in ("RGBA", "LA", "PA") or (img.mode == "P" and "transparency" in img.info):
            alpha = img.convert("RGBA").split()[-1]
        base = img.convert("RGB")
        if b != 1.0: base = ImageEnhance.Brightness(base).enhance(b)
        if c != 1.0: base = ImageEnhance.Contrast(base).enhance(c)
        if s != 1.0: base = ImageEnhance.Color(base).enhance(s)
        if alpha is not None:
            base = base.convert("RGBA"); base.putalpha(alpha)
        img = base

    if params.get("auto_wb"):
        img = apply_auto_wb(img)

    if params.get("auto_contrast"):
        img = ImageOps.autocontrast(img.convert("RGB"), cutoff=1)
    if params.get("ai_enhance"):
        img = apply_ai_enhance(img)

    if params.get("radius", 0) > 0:
        img = apply_rounded_corners(img, params["radius"])

    if params.get("border_width", 0) > 0:
        img = apply_border(img, params["border_width"], params.get("border_color", "white"))

    if params.get("wm_enable") and params.get("wm_text"):
        txt = params["wm_text"].replace("{index}", str(idx)).replace("{name}", orig_name)
        img = apply_watermark(img, txt, params.get("wm_pos", "bottom-right"),
                              params.get("wm_size", 36), params.get("wm_opacity", 128))

    target_size = params.get("out_size")
    if target_size and target_size.lower() not in ("", "原图", "original", "ảnh gốc", "Ảnh gốc"):
        try:
            if re.fullmatch(r"\d+(\.\d+)?%", target_size.strip()):
                _f = float(target_size.strip().rstrip("%")) / 100.0
                tw, th = max(1, int(img.width * _f)), max(1, int(img.height * _f))
            else:
                tw, th = parse_size(target_size)
            pad_color = (255, 255, 255)
            if params.get("fill") == "transparent" and img.mode in ("RGBA", "LA"):
                pad_color = (0, 0, 0, 0)
                if img.mode != "RGBA": img = img.convert("RGBA")
            img = ImageOps.pad(img, (tw, th), color=pad_color, method=resample)
        except Exception as e:
            print(f"Force size failed: {e}")

    return img, crop_status, conf

def load_image(path: Path) -> Image.Image:
    im = Image.open(path)
    im.load()
    return ImageOps.exif_transpose(im)

def save_image(img, dst: Path, orig_format=None, exif=None, icc=None, dpi=None,
               qtables=None, quality=None, to_format=None):
    fmt = (to_format or orig_format or "").upper()
    if fmt in ("JPG", "MPO"): fmt = "JPEG"
    if not fmt:
        fmt = {".jpg": "JPEG", ".png": "PNG", ".bmp": "BMP",
               ".webp": "WEBP", ".tif": "TIFF"}.get(dst.suffix.lower(), "PNG")
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_name(f".__tmp__{os.getpid()}_{threading.get_ident()}_{dst.name}")

    kw = {}
    if exif: kw["exif"] = exif
    if icc: kw["icc_profile"] = icc
    if dpi: kw["dpi"] = dpi

    try:
        if fmt == "JPEG":
            if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
                rgba = img.convert("RGBA")
                bg = Image.new("RGB", rgba.size, (255, 255, 255))
                bg.paste(rgba, mask=rgba.split()[-1])
                img = bg
            elif img.mode not in ("RGB", "L", "CMYK"):
                img = img.convert("RGB")

            jkw = dict(kw)
            if quality is not None: jkw["quality"] = int(quality)
            elif qtables: jkw["qtables"] = qtables
            else: jkw["quality"] = 92
            try: img.save(tmp, format=fmt, **jkw)
            except Exception:
                jkw.pop("qtables", None); jkw["quality"] = int(quality or 92)
                img.save(tmp, format=fmt, **jkw)
        else:
            if quality is not None and fmt in ("WEBP",): kw["quality"] = int(quality)
            img.save(tmp, format=fmt, **kw)
        os.replace(tmp, dst)
    finally:
        if tmp.exists():
            try: tmp.unlink()
            except OSError: pass

# ---------------- 数据结构与 UI 组件 -----------------

@dataclass
class CropScheme:
    spec: str
    ref_size: list = field(default_factory=list)
    strategy: str = "normalize"
    percent_spec: str = ""
    box: list = field(default_factory=list)
    force_size: Optional[str] = None

    def resolve_for(self, target_size: tuple[int, int]) -> str:
        """把裁剪方案换算到目标尺寸；strategy 决定换算方式。"""
        tw, th = target_size
        strat = (self.strategy or "normalize").strip().lower()
        kind = self.spec.partition(":")[0].strip().lower()

        # 与尺寸无关的规范（百分比/比例/居中/边距）直接用
        if kind in ("percent", "pct", "%", "ratio", "center", "margin", "anchor"):
            return self.spec

        if strat == "normalize" and self.percent_spec:
            return self.percent_spec

        if kind == "box" and self.box and self.ref_size and len(self.ref_size) == 2:
            rw, rh = self.ref_size
            if rw > 0 and rh > 0:
                x1, y1, x2, y2 = self.box
                if strat == "exact" and (rw, rh) == (tw, th):
                    return self.spec                      # 同尺寸：像素级精确
                if strat == "anchor":
                    bw, bh = min(x2 - x1, tw), min(y2 - y1, th)
                    cx, cy = tw / 2, th / 2
                    return (f"box:{max(0, int(cx - bw / 2))},{max(0, int(cy - bh / 2))},"
                            f"{int(cx + bw / 2)},{int(cy + bh / 2)}")
                sx, sy = tw / rw, th / rh
                nx1, nx2 = sorted((max(0, min(tw, int(round(x1 * sx)))), max(0, min(tw, int(round(x2 * sx))))))
                ny1, ny2 = sorted((max(0, min(th, int(round(y1 * sy)))), max(0, min(th, int(round(y2 * sy))))))
                if nx2 - nx1 < 1: nx2 = nx1 + 1
                if ny2 - ny1 < 1: ny2 = ny1 + 1
                return f"box:{nx1},{ny1},{nx2},{ny2}"
        return self.spec

    def to_dict(self): return asdict(self)

    @classmethod
    def from_dict(cls, d):
        if isinstance(d, str): return cls(spec=d)
        return cls(spec=d.get("spec", ""), ref_size=d.get("ref_size", []),
                   strategy=d.get("strategy", "normalize"), percent_spec=d.get("percent_spec", ""),
                   box=d.get("box", []), force_size=d.get("force_size"))

    @classmethod
    def from_crop_result(cls, r, strat):
        box = list(r["box"])
        iw, ih = r["image_size"]
        pct = (f"percent:{box[0]/iw*100:.3f},{box[1]/ih*100:.3f},"
               f"{box[2]/iw*100:.3f},{box[3]/ih*100:.3f}")
        return cls(spec=r["spec"], ref_size=[iw, ih], strategy=strat,
                   percent_spec=pct, box=box, force_size=r.get("force_size"))

class ToolTip:
    def __init__(self, widget, text):
        self.widget = widget
        self.text = text
        self.tipwindow = None
        widget.bind("<Enter>", self.show_tip)
        widget.bind("<Leave>", self.hide_tip)
        widget.bind("<Destroy>", self.hide_tip, add="+")

    def show_tip(self, event=None):
        if self.tipwindow or not self.text: return
        try:
            x, y, cx, cy = (self.widget.bbox("insert") if self.widget.winfo_class() in ("Entry", "Text") else (0, 0, 0, 0))
            x = x + self.widget.winfo_rootx() + 25
            y = y + cy + self.widget.winfo_rooty() + 20
        except Exception:
            return
        self.tipwindow = tw = tk.Toplevel(self.widget)
        tw.wm_overrideredirect(1)
        tw.wm_geometry("+%d+%d" % (x, y))
        label = tk.Label(tw, text=self.text, justify=tk.LEFT, background="#ffffe0",
                         relief=tk.SOLID, borderwidth=1, font=("tahoma", "9", "normal"))
        label.pack(ipadx=2, ipady=2)

    def hide_tip(self, event=None):
        tw = self.tipwindow
        self.tipwindow = None
        if tw:
            try: tw.destroy()
            except Exception: pass

class MarginDialog(simpledialog.Dialog):
    def __init__(self, parent, title, L):
        self.L = L
        super().__init__(parent, title)

    def body(self, master):
        ttk.Label(master, text=self.L["margin_top"]).grid(row=0, column=0, sticky="w", pady=2)
        ttk.Label(master, text=self.L["margin_bottom"]).grid(row=1, column=0, sticky="w", pady=2)
        ttk.Label(master, text=self.L["margin_left"]).grid(row=2, column=0, sticky="w", pady=2)
        ttk.Label(master, text=self.L["margin_right"]).grid(row=3, column=0, sticky="w", pady=2)

        self.v_top = tk.StringVar(value="10")
        self.v_bottom = tk.StringVar(value="10")
        self.v_left = tk.StringVar(value="10")
        self.v_right = tk.StringVar(value="10")

        ttk.Entry(master, textvariable=self.v_top, width=10).grid(row=0, column=1, padx=5)
        ttk.Entry(master, textvariable=self.v_bottom, width=10).grid(row=1, column=1, padx=5)
        ttk.Entry(master, textvariable=self.v_left, width=10).grid(row=2, column=1, padx=5)
        ttk.Entry(master, textvariable=self.v_right, width=10).grid(row=3, column=1, padx=5)
        return None

    def validate(self):
        try:
            t = int(self.v_top.get()); b = int(self.v_bottom.get())
            l = int(self.v_left.get()); r = int(self.v_right.get())
            if t < 0 or b < 0 or l < 0 or r < 0:
                raise ValueError
        except ValueError:
            messagebox.showerror("Error", "Values must be non-negative integers.", parent=self)
            return False
        return True

    def apply(self):
        t, b, l, r = self.v_top.get(), self.v_bottom.get(), self.v_left.get(), self.v_right.get()
        self.result = f"margin:{t},{b},{l},{r}"

class CropDialog(tk.Toplevel):
    def __init__(self, master, image: Image.Image, title, lang_dict, size_presets, last_state=None):
        super().__init__(master)
        self.title(title)
        self.geometry("1100x850")
        self.transient(master)
        self.grab_set()
        self.focus_force()

        self.image = image
        self.result = None
        self.scale = 1.0
        self.offset = (0, 0)
        self.box = None
        self.drag_mode = None
        self.drag_start = None
        self.orig_box = None
        self.aspect_ratio = None
        self.target_force_size = None
        self._photo = None
        self._L = lang_dict
        self.size_presets = size_presets # 字典，按顺序

        self.rotate_angle = 0
        self.flip_state = ""

        if last_state:
            self.aspect_ratio = last_state.get("aspect_ratio")
            self.target_force_size = last_state.get("target_force_size")

        self._build()
        self._apply_last_state(last_state)

        self.canvas.bind("<MouseWheel>", self._on_zoom)
        self.canvas.bind("<Motion>", self._update_magnifier)
        self.bind("<Left>", lambda e: self._nudge(-1, 0))
        self.bind("<Right>", lambda e: self._nudge(1, 0))
        self.bind("<Up>", lambda e: self._nudge(0, -1))
        self.bind("<Down>", lambda e: self._nudge(0, 1))
        self.bind("<Shift-Left>", lambda e: self._nudge(-10, 0))
        self.bind("<Shift-Right>", lambda e: self._nudge(10, 0))
        self.bind("<Shift-Up>", lambda e: self._nudge(0, -10))
        self.bind("<Shift-Down>", lambda e: self._nudge(0, 10))

        self.after(50, self._fit_image)

    def _Lget(self, k, default=""):
        return self._L.get(k, default)

    def _apply_last_state(self, last_state):
        if not last_state: return
        if last_state.get("lock_ratio"):
            self.lock_var.set(True)
        if last_state.get("quick_size"):
            self.quick_size_var.set(last_state["quick_size"])
        if last_state.get("force_var"):
            self.force_var.set(True)

    def _rotate_image(self, angle):
        self.rotate_angle = (self.rotate_angle + angle) % 360
        fill = (0, 0, 0, 0) if self.master.fill.get() == "transparent" else (255, 255, 255)
        self.image = self.image.rotate(-angle, expand=True, resample=_RS.BICUBIC, fillcolor=fill)
        self._reset_box()
        self._fit_image()

    def _flip_image(self, axis):
        if axis == "h":
            self.image = ImageOps.mirror(self.image)
            self.flip_state = "" if "h" in self.flip_state else ("hv" if "v" in self.flip_state else "h")
        else:
            self.image = ImageOps.flip(self.image)
            self.flip_state = "" if "v" in self.flip_state else ("hv" if "h" in self.flip_state else "v")
        self._reset_box()
        self._fit_image()

    def _on_zoom(self, event):
        delta = 1.1 if event.delta > 0 else 0.9
        mx, my = event.x, event.y
        ix = (mx - self.offset[0]) / self.scale
        iy = (my - self.offset[1]) / self.scale
        new_scale = self.scale * delta
        if 0.05 < new_scale < 20:
            self.scale = new_scale
            self.offset = (mx - ix * self.scale, my - iy * self.scale)
            self._redraw()

    def _update_magnifier(self, event):
        if not self.box or not self._photo: return
        c = self.canvas
        c.delete("magnifier")
        ix, iy = self._to_image(event.x, event.y)
        iw, ih = self.image.size
        if not (0 <= ix < iw and 0 <= iy < ih): return
        r = 30; box_r = 120
        x1, y1 = max(0, int(ix - r)), max(0, int(iy - r))
        x2, y2 = min(iw, int(ix + r)), min(ih, int(iy + r))
        crop_img = self.image.crop((x1, y1, x2, y2))
        crop_img = crop_img.resize((box_r * 2, box_r * 2), _RS.NEAREST)
        self._mag_photo = ImageTk.PhotoImage(crop_img)
        cw = c.winfo_width()
        c.create_image(cw - 130, 130, image=self._mag_photo, tags="magnifier")
        c.create_rectangle(cw - 130 - box_r, 130 - box_r, cw - 130 + box_r, 130 + box_r,
                           outline="#ef4444", width=2, tags="magnifier")

    def _nudge(self, dx, dy):
        if not self.box: return
        iw, ih = self.image.size
        x1, y1, x2, y2 = self.box
        if x1 + dx >= 0 and x2 + dx <= iw: x1 += dx; x2 += dx
        if y1 + dy >= 0 and y2 + dy <= ih: y1 += dy; y2 += dy
        self.box = [x1, y1, x2, y2]
        self._update_coords()
        self._redraw()

    def _build(self):
        top_bar = ttk.Frame(self, padding=(8, 8, 8, 0)); top_bar.pack(fill="x")
        ttk.Label(top_bar, text=self._Lget("rotate_flip", "Rotate/Flip:")).pack(side="left", padx=(0, 6))
        ttk.Button(top_bar, text=self._Lget("rot_left", "↺"), width=7,
                   command=lambda: self._rotate_image(-90)).pack(side="left", padx=2)
        ttk.Button(top_bar, text=self._Lget("rot_right", "↻"), width=7,
                   command=lambda: self._rotate_image(90)).pack(side="left", padx=2)
        ttk.Button(top_bar, text=self._Lget("rot_180", "180°"), width=7,
                   command=lambda: self._rotate_image(180)).pack(side="left", padx=2)
        ttk.Button(top_bar, text=self._Lget("flip_h_btn", "H"), width=8,
                   command=lambda: self._flip_image("h")).pack(side="left", padx=2)
        ttk.Button(top_bar, text=self._Lget("flip_v_btn", "V"), width=8,
                   command=lambda: self._flip_image("v")).pack(side="left", padx=2)
        
        # 吸附开关
        self.snap_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(top_bar, text=self._Lget("snap_enable", "🧲 Snap"), variable=self.snap_var).pack(side="left", padx=15)

        top = ttk.Frame(self, padding=8); top.pack(fill="x")
        self.mode_var = tk.StringVar(value="percent")
        ttk.Radiobutton(top, text="%", variable=self.mode_var, value="percent",
                        command=self._update_coords).pack(side="left", padx=6)
        ttk.Radiobutton(top, text="px", variable=self.mode_var, value="box",
                        command=self._update_coords).pack(side="left")

        top2 = ttk.Frame(self, padding=(8, 0, 8, 8)); top2.pack(fill="x")
        ttk.Label(top2, text=self._Lget("preset_label", "Preset:")).pack(side="left")
        self.size_cb = ttk.Combobox(top2, width=12); self.size_cb.pack(side="left", padx=4)
        self._refresh_size_cb()
        ttk.Button(top2, text=self._Lget("apply", "Apply"), width=6,
                   command=self._apply_size_preset).pack(side="left", padx=2)
        
        ttk.Button(top2, text="⬆", width=3, command=self._move_size_preset_up).pack(side="left", padx=1)
        ttk.Button(top2, text="⬇", width=3, command=self._move_size_preset_down).pack(side="left", padx=1)
        ttk.Button(top2, text="🗑", width=3, command=self._delete_size_preset).pack(side="left", padx=1)
        
        ttk.Button(top2, text=self._Lget("save_box", "Save"), width=9,
                   command=self._save_size_preset).pack(side="left", padx=2)

        self.lock_var = tk.BooleanVar(value=False)
        self.force_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(top2, text=self._Lget("lock_ratio", "Lock ratio"),
                        variable=self.lock_var, command=self._update_aspect_ratio).pack(side="left", padx=10)
        ttk.Checkbutton(top2, text=self._Lget("force_scale", "Force size"),
                        variable=self.force_var).pack(side="left", padx=10)

        top3 = ttk.Frame(self, padding=(8, 0, 8, 8)); top3.pack(fill="x")
        ttk.Label(top3, text=self._Lget("direct_size", "Input (WxH):")).pack(side="left")
        self.quick_size_var = tk.StringVar(value="800x600")
        ttk.Entry(top3, textvariable=self.quick_size_var, width=12).pack(side="left", padx=4)
        ttk.Button(top3, text=self._Lget("apply_size", "Apply size"),
                   command=self._apply_quick_size).pack(side="left")

        body = ttk.Frame(self, padding=(8, 0)); body.pack(fill="both", expand=True)
        self.canvas = tk.Canvas(body, bg="#111827", highlightthickness=0); self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<ButtonPress-1>", self._on_press)
        self.canvas.bind("<B1-Motion>", self._on_drag)
        self.canvas.bind("<ButtonRelease-1>", self._on_release)
        self.canvas.bind("<Configure>", lambda e: self._fit_image())

        coord = ttk.Frame(self, padding=8); coord.pack(fill="x")
        self.var_x1 = tk.StringVar(); self.var_y1 = tk.StringVar()
        self.var_x2 = tk.StringVar(); self.var_y2 = tk.StringVar()
        self.var_w = tk.StringVar(); self.var_h = tk.StringVar()

        r1 = ttk.Frame(coord); r1.pack(fill="x")
        for var, label in [(self.var_x1, "X1"), (self.var_y1, "Y1"), (self.var_x2, "X2"), (self.var_y2, "Y2")]:
            ttk.Label(r1, text=label).pack(side="left")
            ttk.Entry(r1, textvariable=var, width=8).pack(side="left", padx=(2, 10))
            var.trace_add("write", lambda *a: self._on_coord_edit())

        r2 = ttk.Frame(coord); r2.pack(fill="x", pady=(4, 0))
        for var, label in [(self.var_w, self._Lget("width_w", "W")), (self.var_h, self._Lget("height_h", "H"))]:
            ttk.Label(r2, text=label).pack(side="left")
            ttk.Entry(r2, textvariable=var, width=8).pack(side="left", padx=(2, 10))
            var.trace_add("write", lambda *a: self._on_wh_edit())
        self.lbl_info = ttk.Label(r2, text="", foreground="#6b7280"); self.lbl_info.pack(side="left", padx=10)

        bottom = ttk.Frame(self, padding=8); bottom.pack(fill="x")
        ttk.Button(bottom, text=self._Lget("reset", "Reset"), command=self._reset_box).pack(side="left")
        ttk.Button(bottom, text=self._Lget("all", "All"), command=self._select_all).pack(side="left", padx=4)
        ttk.Button(bottom, text=self._Lget("center_snap", "Center"), command=self._center_box).pack(side="left", padx=4)
        ttk.Button(bottom, text=self._Lget("get_size", "📋 Get size"), command=self._get_size).pack(side="left", padx=10)
        ttk.Button(bottom, text=self._Lget("cancel", "Cancel"), command=self.destroy).pack(side="right")
        ttk.Button(bottom, text=self._Lget("ok", "OK"), style="Go.TButton",
                   command=self._on_ok).pack(side="right", padx=6)
        ttk.Button(bottom, text=self._Lget("apply_input_ok", "应用输入尺寸"),
                   command=self._apply_quick_size_and_ok).pack(side="right", padx=6)

        w, h = self.image.size; self.box = [0, 0, w, h]; self._update_coords()

    def _center_box(self):
        if not self.box: return
        iw, ih = self.image.size
        w = self.box[2] - self.box[0]
        h = self.box[3] - self.box[1]
        x1 = (iw - w) // 2
        y1 = (ih - h) // 2
        self.box = [x1, y1, x1 + w, y1 + h]
        self._update_coords(); self._redraw()

    def _apply_quick_size(self):
        try:
            tw, th = parse_size(self.quick_size_var.get())
            self._apply_target_size(tw, th)
        except Exception as e:
            messagebox.showerror(self._Lget("warn_title", "Error"),
                                 self._Lget("size_err", "Invalid size: {e}").format(e=e), parent=self)

    def _apply_quick_size_and_ok(self):
        self._apply_quick_size()
        self._on_ok()

    def _apply_target_size(self, target_w, target_h):
        if not self.box:
            w, h = self.image.size; cx, cy = w // 2, h // 2
        else:
            cx = (self.box[0] + self.box[2]) // 2; cy = (self.box[1] + self.box[3]) // 2
        nw, nh = target_w, target_h
        nx1 = max(0, cx - nw // 2); ny1 = max(0, cy - nh // 2)
        nx2 = min(self.image.width, nx1 + nw); ny2 = min(self.image.height, ny1 + nh)
        if nx2 - nx1 < nw: nx1 = max(0, nx2 - nw)
        if ny2 - ny1 < nh: ny1 = max(0, ny2 - nh)
        self.box = [nx1, ny1, nx2, ny2]
        self.aspect_ratio = target_w / target_h
        self.lock_var.set(True)
        self.target_force_size = f"{target_w}x{target_h}"
        self.force_var.set(True)
        self._update_coords(); self._redraw()

    def _refresh_size_cb(self):
        keys = list(self.size_presets.keys())
        self.size_cb.configure(values=keys)
        if not self.size_cb.get() or self.size_cb.get() not in keys:
            self.size_cb.set(keys[0] if keys else "")

    def _update_aspect_ratio(self):
        if not self.lock_var.get(): self.aspect_ratio = None; return
        val = self.size_cb.get()
        if not val or val not in self.size_presets: self.aspect_ratio = None; return
        w, h = self.size_presets[val]
        if w == 0 and h == 0: self.aspect_ratio = None; return
        self.aspect_ratio = w / h

    def _apply_size_preset(self):
        val = self.size_cb.get()
        if not val or val not in self.size_presets: return
        w, h = self.size_presets[val]
        
        if w == 0 and h == 0:
            self.lock_var.set(False); self.aspect_ratio = None; return
            
        if w <= 20 and h <= 20:
            self.aspect_ratio = w / h
            self.lock_var.set(True)
            self._adjust_box_to_ratio()
        else:
            self.aspect_ratio = w / h
            self._apply_target_size(w, h)

    def _save_size_preset(self):
        if not self.box: return
        w, h = self.box[2] - self.box[0], self.box[3] - self.box[1]
        msg = self._Lget("save_size_msg", "Current: {w}x{h}\nEnter name:").format(w=w, h=h)
        name = simpledialog.askstring(self._Lget("save_size_title", "Save size"), msg, parent=self)
        if name:
            self.size_presets[name] = [w, h]; self._refresh_size_cb(); self.size_cb.set(name)
            if hasattr(self.master, 'save_size_presets'): self.master.save_size_presets()

    def _move_size_preset_up(self):
        name = self.size_cb.get()
        if not name or name not in self.size_presets: return
        items = list(self.size_presets.items())
        i = [x[0] for x in items].index(name)
        if i <= 0: return
        items[i-1], items[i] = items[i], items[i-1]
        self.size_presets.clear()
        self.size_presets.update(items)
        self._refresh_size_cb()
        self.size_cb.set(name)
        if hasattr(self.master, 'save_size_presets'): self.master.save_size_presets()

    def _move_size_preset_down(self):
        name = self.size_cb.get()
        if not name or name not in self.size_presets: return
        items = list(self.size_presets.items())
        i = [x[0] for x in items].index(name)
        if i >= len(items) - 1: return
        items[i], items[i+1] = items[i+1], items[i]
        self.size_presets.clear()
        self.size_presets.update(items)
        self._refresh_size_cb()
        self.size_cb.set(name)
        if hasattr(self.master, 'save_size_presets'): self.master.save_size_presets()

    def _delete_size_preset(self):
        name = self.size_cb.get()
        if name and name in self.size_presets:
            del self.size_presets[name]
            self._refresh_size_cb()
            self.size_cb.set(list(self.size_presets.keys())[0] if self.size_presets else "")
            if hasattr(self.master, 'save_size_presets'): self.master.save_size_presets()

    def _adjust_box_to_ratio(self):
        if not self.aspect_ratio or not self.box: return
        cx = (self.box[0] + self.box[2]) // 2; cy = (self.box[1] + self.box[3]) // 2
        w = self.box[2] - self.box[0]; h = self.box[3] - self.box[1]
        if w / h > self.aspect_ratio: nw = int(h * self.aspect_ratio); nh = h
        else: nw = w; nh = int(w / self.aspect_ratio)
        nx1 = max(0, cx - nw // 2); ny1 = max(0, cy - nh // 2)
        nx2 = min(self.image.width, nx1 + nw); ny2 = min(self.image.height, ny1 + nh)
        if nx2 - nx1 < nw: nx1 = max(0, nx2 - nw)
        if ny2 - ny1 < nh: ny1 = max(0, ny2 - nh)
        self.box = [nx1, ny1, nx2, ny2]
        self._update_coords(); self._redraw()

    def _fit_image(self):
        cw = self.canvas.winfo_width(); ch = self.canvas.winfo_height()
        if cw < 10 or ch < 10: return
        iw, ih = self.image.size; self.scale = min(cw / iw, ch / ih, 1.0) * 0.95
        dw, dh = int(iw * self.scale), int(ih * self.scale); self.offset = ((cw - dw) // 2, (ch - dh) // 2)
        self._redraw()

    def _to_canvas(self, x, y): return self.offset[0] + x * self.scale, self.offset[1] + y * self.scale
    def _to_image(self, cx, cy): return (cx - self.offset[0]) / self.scale, (cy - self.offset[1]) / self.scale

    def _redraw(self):
        c = self.canvas; c.delete("all")
        iw, ih = self.image.size
        dw, dh = int(iw * self.scale), int(ih * self.scale)
        disp = self.image.resize((dw, dh), _RS.LANCZOS)
        if disp.mode not in ("RGB", "L"):
            bg = Image.new("RGB", disp.size, (17, 24, 39))
            if disp.mode in ("RGBA", "LA"): bg.paste(disp, mask=disp.split()[-1])
            disp = bg
        self._photo = ImageTk.PhotoImage(disp)
        c.create_image(self.offset[0], self.offset[1], image=self._photo, anchor="nw")

        if not self.box: return
        x1, y1 = self._to_canvas(self.box[0], self.box[1]); x2, y2 = self._to_canvas(self.box[2], self.box[3])
        ox, oy = self.offset
        c.create_rectangle(ox, oy, x1, oy + dh, fill="#000", stipple="gray50", outline="")
        c.create_rectangle(x2, oy, ox + dw, oy + dh, fill="#000", stipple="gray50", outline="")
        c.create_rectangle(x1, oy, x2, y1, fill="#000", stipple="gray50", outline="")
        c.create_rectangle(x1, y2, x2, oy + dh, fill="#000", stipple="gray50", outline="")
        c.create_rectangle(x1, y1, x2, y2, outline="#22d3ee", width=2)

        for i in (1, 2):
            c.create_line(x1 + (x2 - x1) * i / 3, y1, x1 + (x2 - x1) * i / 3, y2, fill="#22d3ee", dash=(3, 3))
            c.create_line(x1, y1 + (y2 - y1) * i / 3, x2, y1 + (y2 - y1) * i / 3, fill="#22d3ee", dash=(3, 3))

        for hx, hy in [(x1, y1), ((x1 + x2) / 2, y1), (x2, y1), (x1, (y1 + y2) / 2),
                       (x2, (y1 + y2) / 2), (x1, y2), ((x1 + x2) / 2, y2), (x2, y2)]:
            c.create_rectangle(hx - 4, hy - 4, hx + 4, hy + 4, fill="white", outline="#0e7490")

    def _hit_handle(self, cx, cy):
        if not self.box: return None
        x1, y1 = self._to_canvas(self.box[0], self.box[1]); x2, y2 = self._to_canvas(self.box[2], self.box[3])
        pos = {"nw": (x1, y1), "n": ((x1 + x2) / 2, y1), "ne": (x2, y1), "w": (x1, (y1 + y2) / 2),
               "e": (x2, (y1 + y2) / 2), "sw": (x1, y2), "s": ((x1 + x2) / 2, y2), "se": (x2, y2)}
        for name, (hx, hy) in pos.items():
            if abs(cx - hx) < 8 and abs(cy - hy) < 8: return name
        if x1 <= cx <= x2 and y1 <= cy <= y2: return "move"
        return None

    def _on_press(self, e):
        h = self._hit_handle(e.x, e.y); self.drag_start = (e.x, e.y)
        self.orig_box = list(self.box) if self.box else None; self.drag_mode = h if h else "new"

    def _on_drag(self, e):
        if not self.drag_start: return
        ix, iy = self._to_image(e.x, e.y); iw, ih = self.image.size
        ix = max(0, min(iw, ix)); iy = max(0, min(ih, iy))
        sx, sy = self._to_image(*self.drag_start); sx = max(0, min(iw, sx)); sy = max(0, min(ih, sy))

        if self.snap_var.get():
            snap_x = 5 / self.scale
            if ix < snap_x: ix = 0
            elif ix > iw - snap_x: ix = iw
            if iy < snap_x: iy = 0
            elif iy > ih - snap_x: iy = ih

        if self.drag_mode == "new":
            x1, y1, x2, y2 = int(min(sx, ix)), int(min(sy, iy)), int(max(sx, ix)), int(max(sy, iy))
            if self.aspect_ratio:
                w, h = x2 - x1, y2 - y1
                if w / max(h, 1) > self.aspect_ratio: w = int(h * self.aspect_ratio)
                else: h = int(w / self.aspect_ratio)
                x2 = x1 + w if ix > sx else x1 - w
                y2 = y1 + h if iy > sy else y1 - h
                x1, x2 = sorted((x1, x2)); y1, y2 = sorted((y1, y2))
                x2 = min(x2, iw); y2 = min(y2, ih)
            if x2 - x1 >= 8 and y2 - y1 >= 8: self.box = [x1, y1, x2, y2]

        elif self.drag_mode == "move":
            b = self.orig_box; dx, dy = int(ix - sx), int(iy - sy); bw, bh = b[2] - b[0], b[3] - b[1]
            nx1 = max(0, min(iw - bw, b[0] + dx)); ny1 = max(0, min(ih - bh, b[1] + dy))
            self.box = [nx1, ny1, nx1 + bw, ny1 + bh]

        else:
            b = list(self.orig_box)
            if "n" in self.drag_mode: b[1] = int(iy)
            if "s" in self.drag_mode: b[3] = int(iy)
            if "w" in self.drag_mode: b[0] = int(ix)
            if "e" in self.drag_mode: b[2] = int(ix)
            b[0], b[2] = sorted((max(0, b[0]), min(iw, b[2])))
            b[1], b[3] = sorted((max(0, b[1]), min(ih, b[3])))

            if self.aspect_ratio and (b[2] - b[0] >= 8 and b[3] - b[1] >= 8):
                w, h = b[2] - b[0], b[3] - b[1]
                if w / h > self.aspect_ratio:
                    w = int(h * self.aspect_ratio)
                    if "e" in self.drag_mode: b[2] = b[0] + w
                    else: b[0] = b[2] - w
                else:
                    h = int(w / self.aspect_ratio)
                    if "s" in self.drag_mode: b[3] = b[1] + h
                    else: b[1] = b[3] - h
                b[0], b[2] = max(0, b[0]), min(iw, b[2]); b[1], b[3] = max(0, b[1]), min(ih, b[3])
            if b[2] - b[0] >= 8 and b[3] - b[1] >= 8: self.box = b

        if self.drag_mode in ("move", "new") and self.box and self.snap_var.get():
            cx = (self.box[0] + self.box[2]) / 2; cy = (self.box[1] + self.box[3]) / 2
            center_tol = 10 / self.scale
            if abs(cx - iw / 2) < center_tol:
                dx = int(iw / 2 - cx); self.box[0] += dx; self.box[2] += dx
            if abs(cy - ih / 2) < center_tol:
                dy = int(ih / 2 - cy); self.box[1] += dy; self.box[3] += dy

        self._update_coords(); self._redraw()

    def _on_release(self, e):
        self.drag_start = None
        self.drag_mode = None

    def _on_coord_edit(self):
        if getattr(self, "_updating", False): return
        try:
            x1, y1, x2, y2 = (float(self.var_x1.get()), float(self.var_y1.get()),
                              float(self.var_x2.get()), float(self.var_y2.get()))
        except ValueError:
            return
        iw, ih = self.image.size
        if self.mode_var.get() == "percent":
            x1, x2, y1, y2 = x1 / 100 * iw, x2 / 100 * iw, y1 / 100 * ih, y2 / 100 * ih
        b = [int(max(0, min(iw, x1))), int(max(0, min(ih, y1))),
             int(max(0, min(iw, x2))), int(max(0, min(ih, y2)))]
        b[0], b[2] = sorted((b[0], b[2])); b[1], b[3] = sorted((b[1], b[3]))
        if b[2] - b[0] >= 1 and b[3] - b[1] >= 1:
            self.box = b; self._redraw(); self._update_wh_info()

    def _on_wh_edit(self):
        if getattr(self, "_updating", False): return
        try:
            w, h = float(self.var_w.get()), float(self.var_h.get())
        except ValueError:
            return
        if not self.box: return
        x1, y1 = self.box[0], self.box[1]; x2 = x1 + w; y2 = y1 + h
        b = [int(max(0, x1)), int(max(0, y1)), int(min(self.image.width, x2)), int(min(self.image.height, y2))]
        if b[2] - b[0] >= 1 and b[3] - b[1] >= 1:
            self.box = b; self._redraw(); self._update_coord_info()

    def _update_coords(self):
        if not self.box: return
        self._updating = True
        try:
            self._update_coord_info(); self._update_wh_info()
        finally:
            self._updating = False

    def _update_coord_info(self):
        iw, ih = self.image.size
        if self.mode_var.get() == "percent":
            self.var_x1.set(f"{self.box[0]/iw*100:.2f}"); self.var_y1.set(f"{self.box[1]/ih*100:.2f}")
            self.var_x2.set(f"{self.box[2]/iw*100:.2f}"); self.var_y2.set(f"{self.box[3]/ih*100:.2f}")
        else:
            self.var_x1.set(str(self.box[0])); self.var_y1.set(str(self.box[1]))
            self.var_x2.set(str(self.box[2])); self.var_y2.set(str(self.box[3]))
        self._update_info()

    def _update_wh_info(self):
        w, h = self.box[2] - self.box[0], self.box[3] - self.box[1]
        self.var_w.set(str(w)); self.var_h.set(str(h))
        self._update_info()

    def _update_info(self):
        if not self.box: return
        w, h = self.box[2] - self.box[0], self.box[3] - self.box[1]
        self.lbl_info.configure(text=self._Lget("ratio_lbl", "Ratio {r:.2f}").format(r=w / max(h, 1)))

    def _reset_box(self):
        self.box = None; self.target_force_size = None; self.force_var.set(False)
        self._update_coords(); self._redraw()

    def _select_all(self):
        w, h = self.image.size; self.box = [0, 0, w, h]; self.target_force_size = None
        self.force_var.set(False); self._update_coords(); self._redraw()

    def _get_size(self):
        if not self.box: return
        w, h = self.box[2] - self.box[0], self.box[3] - self.box[1]
        if hasattr(self.master, 'final_size'):
            msg = self._Lget("get_size_msg", "Size: {w}x{h}\nUse as global?").format(w=w, h=h)
            if messagebox.askyesno(self._Lget("confirm", "Confirm"), msg, parent=self):
                self.master.final_size.set(f"{w}x{h}")

    def _on_ok(self):
        if not self.box or self.box[2] - self.box[0] < 1 or self.box[3] - self.box[1] < 1:
            messagebox.showwarning(self._Lget("warn_title", "Warning"),
                                   self._Lget("warn_no_box", "Please select a valid region first"), parent=self)
            return
        iw, ih = self.image.size
        if self.mode_var.get() == "percent":
            spec = f"percent:{self.box[0]/iw*100:.3f},{self.box[1]/ih*100:.3f},{self.box[2]/iw*100:.3f},{self.box[3]/ih*100:.3f}"
        else:
            spec = f"box:{self.box[0]},{self.box[1]},{self.box[2]},{self.box[3]}"
        force_size = self.target_force_size if self.force_var.get() else None

        self.result = {
            "mode": self.mode_var.get(), "spec": spec, "box": tuple(self.box),
            "image_size": (iw, ih), "strategy": "normalize", "force_size": force_size,
            "rotate_angle": self.rotate_angle, "flip_state": self.flip_state
        }
        self.destroy()

class FeatureLibDialog(tk.Toplevel):
    def __init__(self, master, L):
        super().__init__(master)
        self.title("Library")
        self.geometry("600x500")
        self.transient(master)
        self.grab_set(); self.focus_force()
        self.master = master
        self.L = L

        self.listbox = tk.Listbox(self, font=("Microsoft YaHei", 10))
        self.listbox.pack(side="left", fill="both", expand=True, padx=10, pady=10)

        scroll = ttk.Scrollbar(self, command=self.listbox.yview)
        scroll.pack(side="left", fill="y", pady=10)
        self.listbox.configure(yscrollcommand=scroll.set)

        right_frame = ttk.Frame(self)
        right_frame.pack(side="right", fill="y", padx=10, pady=10)

        self.thumb_lbl = ttk.Label(right_frame, text="Preview")
        self.thumb_lbl.pack(pady=10)

        btn_del = ttk.Button(right_frame, text=self.L.get("preset_del", "Delete"), command=self.delete_item)
        btn_del.pack(side="bottom", pady=10)

        self._photo = None
        self._refresh_list()
        self.listbox.bind("<<ListboxSelect>>", self._on_select)

    def _refresh_list(self):
        self.listbox.delete(0, tk.END)
        for i, item in enumerate(LOADED_FEATURE_LIB):
            self.listbox.insert(tk.END, f"{i+1}. {item['name']} ({item['width']}x{item['height']})")

    def _on_select(self, event):
        sel = self.listbox.curselection()
        if not sel: return
        idx = sel[0]
        item = LOADED_FEATURE_LIB[idx]
        thumb_b64 = item.get("thumb")
        if thumb_b64:
            try:
                img = Image.open(io.BytesIO(base64.b64decode(thumb_b64)))
                img.thumbnail((200, 200))
                self._photo = ImageTk.PhotoImage(img)
                self.thumb_lbl.configure(image=self._photo, text="")
            except Exception:
                self.thumb_lbl.configure(text="Broken", image="")
        else:
            self.thumb_lbl.configure(text="No thumb", image="")

    def delete_item(self):
        sel = self.listbox.curselection()
        if not sel: return
        idx = sel[0]
        del LOADED_FEATURE_LIB[idx]
        self.master._save_feature_lib()
        self._refresh_list()
        self.thumb_lbl.configure(image="", text="Deleted")
        self.master._update_ref_count_label()

# ============================================================
# 主应用
# ============================================================

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.lang_code = "zh"
        self.L = LANG[self.lang_code]
        self.title(self.L["title"])
        self.geometry("1400x900")
        self.minsize(1200, 800)
        
        # ========== 新增：动态加载外部 icon.ico ==========
        icon_path = _app_dir() / "icon.ico"
        if icon_path.exists():
            try:
                self.iconbitmap(str(icon_path))
            except Exception as e:
                print(f"加载图标失败: {e}")
        # ===============================================
        
        # 记忆配置
        self.config_file = Path.home() / ".imgtool_config_v130.json"
        self.saved_config = {}
        if self.config_file.exists():
            try: self.saved_config = json.loads(self.config_file.read_text(encoding="utf-8"))
            except: pass

        self._apply_saved_geometry()
        self.is_dark_mode = self.saved_config.get("is_dark_mode", False)
        self.remember_config = tk.BooleanVar(value=self.saved_config.get("remember_config", True))
        self.clear_manual_after_run = tk.BooleanVar(value=self.saved_config.get("clear_manual_after_run", True))
        
        # 新增配置项
        self.auto_load_folder = tk.BooleanVar(value=self.saved_config.get("auto_load_folder", True))
        self.default_backup = tk.BooleanVar(value=self.saved_config.get("default_backup", True))
        
        load_feature_lib()

        self.folder = tk.StringVar(value=self.saved_config.get("folder", "")); self.recursive = tk.BooleanVar(value=True)
        self.final_size = tk.StringVar(value=self.saved_config.get("final_size", "原图"))
        self.rotate = tk.StringVar(value="0"); self.flip = tk.StringVar(value=""); self.fill = tk.StringVar(value="white")
        self.crop = tk.StringVar(value=self.saved_config.get("crop", "center:800x800")); self.crop_enabled = tk.BooleanVar(value=self.saved_config.get("crop_enabled", False))
        self.scale = tk.StringVar(value=""); self.scale_enabled = tk.BooleanVar(value=False)
        self.auto_contrast = tk.BooleanVar(value=False)
        self.auto_wb = tk.BooleanVar(value=False)

        self.ai_enabled = tk.BooleanVar(value=self.saved_config.get("ai_enabled", False))
        self.ai_engine = tk.StringVar(value=self.saved_config.get("ai_engine", "color"))
        self.ai_enhance = tk.BooleanVar(value=False)
        self.ai_use_lib = tk.BooleanVar(value=True)
        self.ai_review = tk.BooleanVar(value=False)
        self.show_box_global = tk.BooleanVar(value=self.saved_config.get("show_box_global", True))
        
        # 新增策略
        self.ai_crop_strategy = tk.StringVar(value=self.saved_config.get("ai_crop_strategy", "tight"))

        self.ai_fix_shape = tk.BooleanVar(value=False)
        self.ai_box_shape = tk.StringVar(value="")

        self.ai_scale = tk.DoubleVar(value=0.0)
        self.ai_offset_x = tk.StringVar(value="")
        self.ai_offset_y = tk.StringVar(value="")
        self.ai_center_size = tk.StringVar(value="60%")

        self.yolo_model_name = tk.StringVar(value="yolov8s.pt")
        self.sam_model_name = tk.StringVar(value="mobile_sam.pt")

        self.brightness = tk.DoubleVar(value=1.0)
        self.contrast = tk.DoubleVar(value=1.0)
        self.saturation = tk.DoubleVar(value=1.0)

        self.border_enabled = tk.BooleanVar(value=False); self.border_size = tk.IntVar(value=10); self.border_color = tk.StringVar(value="white")
        self.radius_enabled = tk.BooleanVar(value=False); self.radius_size = tk.IntVar(value=20)

        self.wm_enabled = tk.BooleanVar(value=False); self.wm_text = tk.StringVar(value=self.saved_config.get("wm_text", "@Luxshare-ict Lab")); self.wm_pos = tk.StringVar(value="bottom-right")
        self.wm_size = tk.IntVar(value=36); self.wm_opacity = tk.IntVar(value=128)

        self.quality_val = tk.StringVar(value=self.saved_config.get("quality_val", "keep"))
        self.out_format = tk.StringVar(value=self.saved_config.get("out_format", self.tr("format_keep"))); self.out_mode = tk.StringVar(value=self.saved_config.get("out_mode", "overwrite"))
        self.out_dir = tk.StringVar(value=self.saved_config.get("out_dir", "")); self.make_backup = tk.BooleanVar(value=self.saved_config.get("default_backup", True)); self.backup_dir = tk.StringVar()
        self.rename_rule = tk.StringVar(value=""); self.resample_name = tk.StringVar(value="lanczos")
        self.workers = tk.IntVar(value=max(2, min(8, (os.cpu_count() or 4))))

        self.show_result = tk.BooleanVar(value=True)

        self.files: list[Path] = []
        self.file_sizes: dict[str, tuple[int, int]] = {}
        self.preview_idx = 0
        self._preview_photo = None; self._running = False; self._preview_after = None
        self._cancel_event = threading.Event()
        self._ui_queue = queue.Queue()
        self._batch_started_at = 0.0
        self._last_out_dir = None
        self._img_cache: dict[str, Image.Image] = {}

        self.file_overrides = {}
        self.ignore_global_images = set()

        self.manual_queue: dict[str, CropScheme] = {}
        self.global_scheme: Optional[CropScheme] = None
        self.presets = self._load_presets()
        self.size_presets = self._load_size_presets()

        self.last_crop_state = {}

        self._relocalize_labels()
        self._build_style()
        self._build_ui()
        self._refresh_file_count()
        self._poll_ui_queue()

        # ========== 动态加载外部 icon.ico (终极兼容版) ==========
        # 注意：不要再在函数内 import os，使用全局导入即可
        
        # 使用绝对路径，确保无论怎么启动都能找到
        icon_path = os.path.join(str(_app_dir()), "icon.ico")
        
        if os.path.exists(icon_path):
            try:
                # 1. 设置标题栏图标
                self.iconbitmap(default=icon_path)
            except Exception as e:
                print(f"标题栏图标加载失败: {e}")
                
            try:
                # 2. 设置任务栏图标
                img = Image.open(icon_path)
                self._icon_photo = ImageTk.PhotoImage(img)
                self.iconphoto(True, self._icon_photo)
            except Exception as e:
                print(f"任务栏图标加载失败: {e}")
        else:
            print(f"找不到图标文件: {icon_path}")
        # ===============================================
        
        # AI 模型按需懒加载：默认不 import torch（启动快 2-5 秒、省数百 MB 内存）
        self._ai_load_started = False
        self._pending_start = False
        self._ui_ready = False   # UI 构建期间不触发 AI 懒加载
        
        # ========== 启动时自动加载上次文件夹 ==========
        if self.auto_load_folder.get() and self.folder.get():
            if Path(self.folder.get()).exists():
                self._refresh_file_count()
        # ===============================================
        
        # 监听关闭事件保存配置
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self._ui_ready = True

    def _current_geometry(self):
        """记住窗口大小与位置（最大化时不记录）。"""
        try:
            if self.state() != "normal": return ""
            return f"{self.winfo_width()}x{self.winfo_height()}+{self.winfo_x()}+{self.winfo_y()}"
        except Exception:
            return ""

    def _apply_saved_geometry(self):
        geo = (self.saved_config or {}).get("window_geometry", "")
        if not geo: return
        try:
            m = re.fullmatch(r"(\d+)x(\d+)\+(-?\d+)\+(-?\d+)", str(geo).strip())
            if not m: return
            w, h, x, y = (int(v) for v in m.groups())
            sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
            if w < 1200 or h < 800 or w > sw or h > sh: return
            if not (-50 <= x <= sw - 200 and -50 <= y <= sh - 200): return
            self.geometry(f"{w}x{h}+{x}+{y}")
        except Exception:
            pass

    def _relocalize_labels(self):
        """下拉框里以“文字”保存的值要跟随界面语言。"""
        try:
            cur = self.out_format.get()
            keep_labels = ("保持原格式", "Keep original", "Giữ định dạng gốc")
            if cur in keep_labels and cur != self.tr("format_keep"):
                self.out_format.set(self.tr("format_keep"))
        except Exception:
            pass

    def _on_close(self):
        # 无论是否记住配置，都保留基本开关状态
        cfg = {
            "remember_config": self.remember_config.get(),
            "clear_manual_after_run": self.clear_manual_after_run.get(),
            "is_dark_mode": self.is_dark_mode,
            "auto_load_folder": self.auto_load_folder.get(),
            "default_backup": self.default_backup.get(),
        }
        
        # 如果勾选了记住配置，则追加具体的参数
        if self.remember_config.get():
            cfg.update({
                "folder": self.folder.get(), "out_dir": self.out_dir.get(), "out_mode": self.out_mode.get(),
                "final_size": self.final_size.get(), "crop": self.crop.get(), "crop_enabled": self.crop_enabled.get(),
                "ai_enabled": self.ai_enabled.get(), "ai_engine": self.ai_engine.get(), "ai_crop_strategy": self.ai_crop_strategy.get(),
                "wm_text": self.wm_text.get(), "quality_val": self.quality_val.get(),
                "show_box_global": self.show_box_global.get(),
                "out_format": self.out_format.get(),
                "window_geometry": self._current_geometry()
            })
            
        try: self.config_file.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
        except: pass
        
        self.destroy()

    def _open_settings(self):
        """设置窗口：通用 / 默认项 / 高级 三个标签页，支持实时切换主题。"""
        dlg = tk.Toplevel(self)
        dlg.title(self.tr("settings_title"))
        W, H = 580, 560
        dlg.geometry(f"{W}x{H}")
        dlg.resizable(False, False)
        dlg.transient(self)
        dlg.grab_set()
        dlg.focus_force()

        # 居中显示
        self.update_idletasks()
        x = max(0, self.winfo_x() + (self.winfo_width() - W) // 2)
        y = max(0, self.winfo_y() + (self.winfo_height() - H) // 2)
        dlg.geometry(f"+{x}+{y}")

        bg = "#1e1e1e" if self.is_dark_mode else "#f0f0f0"
        dlg.configure(bg=bg)

        self._settings_dlg = dlg

        def close_dialog():
            try: dlg.grab_release()
            except Exception: pass
            self._settings_dlg = None
            dlg.destroy()

        def save_and_close():
            cfg = {
                "remember_config": self.remember_config.get(),
                "clear_manual_after_run": self.clear_manual_after_run.get(),
                "is_dark_mode": self.is_dark_mode,
                "auto_load_folder": self.auto_load_folder.get(),
                "default_backup": self.default_backup.get(),
            }
            if self.remember_config.get():
                cfg.update({
                    "folder": self.folder.get(), "out_dir": self.out_dir.get(), "out_mode": self.out_mode.get(),
                    "final_size": self.final_size.get(), "crop": self.crop.get(), "crop_enabled": self.crop_enabled.get(),
                    "ai_enabled": self.ai_enabled.get(), "ai_engine": self.ai_engine.get(), "ai_crop_strategy": self.ai_crop_strategy.get(),
                    "wm_text": self.wm_text.get(), "quality_val": self.quality_val.get(),
                    "show_box_global": self.show_box_global.get()
                })
            try:
                self.config_file.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
                self.saved_config = cfg
            except Exception as e:
                messagebox.showerror(self.tr("warn_title"), str(e), parent=dlg)
                return
            close_dialog()

        dlg.protocol("WM_DELETE_WINDOW", close_dialog)

        # ---------- 底部按钮（先 pack 到底部，避免被内容挤压） ----------
        ttk.Separator(dlg, orient="horizontal").pack(fill="x", side="bottom")
        btn_bar = ttk.Frame(dlg, padding=(12, 10))
        btn_bar.pack(fill="x", side="bottom")
        ttk.Button(btn_bar, text=self.tr("save_apply"), style="Go.TButton", command=save_and_close).pack(side="right")
        ttk.Button(btn_bar, text=self.tr("cancel"), command=close_dialog).pack(side="right", padx=(0, 8))

        # ---------- 选项卡 ----------
        nb = ttk.Notebook(dlg)
        nb.pack(fill="both", expand=True, padx=12, pady=12)

        tab_general = ttk.Frame(nb); nb.add(tab_general, text=self.tr("settings_tab_general"))
        tab_defaults = ttk.Frame(nb); nb.add(tab_defaults, text=self.tr("settings_tab_defaults"))
        tab_advanced = ttk.Frame(nb); nb.add(tab_advanced, text=self.tr("settings_tab_advanced"))

        # ===== 通用 =====
        box1 = ttk.Labelframe(tab_general, text=self.tr("settings_box_data"), padding=10)
        box1.pack(fill="x", pady=(0, 10))
        ttk.Checkbutton(box1, text=self.tr("remember_config"), variable=self.remember_config).pack(anchor="w", pady=4)
        ttk.Checkbutton(box1, text=self.tr("auto_load_folder"), variable=self.auto_load_folder).pack(anchor="w", pady=4)
        ttk.Checkbutton(box1, text=self.tr("clear_manual_after_run"), variable=self.clear_manual_after_run).pack(anchor="w", pady=4)

        box_theme = ttk.Labelframe(tab_general, text=self.tr("settings_theme"), padding=10)
        box_theme.pack(fill="x")
        theme_row = ttk.Frame(box_theme); theme_row.pack(anchor="w")
        self._settings_theme_var = tk.BooleanVar(master=dlg, value=self.is_dark_mode)
        ttk.Radiobutton(theme_row, text=self.tr("theme_light"), value=False,
                        variable=self._settings_theme_var,
                        command=lambda: self._apply_theme_from_settings(dlg, False)).pack(side="left", padx=(0, 18))
        ttk.Radiobutton(theme_row, text=self.tr("theme_dark"), value=True,
                        variable=self._settings_theme_var,
                        command=lambda: self._apply_theme_from_settings(dlg, True)).pack(side="left")

        # ===== 默认项 =====
        box2 = ttk.Labelframe(tab_defaults, text=self.tr("settings_box_default"), padding=10)
        box2.pack(fill="x")
        ttk.Checkbutton(box2, text=self.tr("default_backup"), variable=self.default_backup).pack(anchor="w", pady=(0, 8))

        def add_row(parent, label, factory):
            r = ttk.Frame(parent); r.pack(fill="x", pady=4)
            ttk.Label(r, text=label, width=10).pack(side="left")
            w = factory(r); w.pack(side="left", fill="x", expand=True)
            return w

        q_vals = [self.tr("quality_keep"), self.tr("quality_95"), self.tr("quality_85"),
                  self.tr("quality_75"), self.tr("quality_60")]
        add_row(box2, self.tr("default_quality"),
                lambda p: ttk.Combobox(p, textvariable=self.quality_val, values=q_vals, state="readonly"))
        add_row(box2, self.tr("default_format"),
                lambda p: ttk.Combobox(p, textvariable=self.out_format,
                                       values=[self.tr("format_keep"), "JPEG", "PNG", "WEBP"], state="readonly"))
        add_row(box2, self.tr("default_workers"),
                lambda p: ttk.Spinbox(p, from_=1, to=16, textvariable=self.workers, width=6))

        # ===== 高级 =====
        def clear_cache():
            self._img_cache.clear()

            def repaint():
                try: self._invalidate_preview()
                except Exception: pass
            repaint()
            messagebox.showinfo(self.tr("ok"), self.tr("cache_cleared"), parent=dlg)

        ttk.Button(tab_advanced, text=self.tr("clear_cache"), command=clear_cache).pack(anchor="w")
        ttk.Separator(tab_advanced, orient="horizontal").pack(fill="x", pady=12)

        def reset_defaults():
            if messagebox.askyesno(self.tr("reset_ask"), self.tr("reset_confirm_msg"), parent=dlg):
                try:
                    if self.config_file.exists(): self.config_file.unlink()
                    messagebox.showinfo(self.tr("ok"), self.tr("reset_ok"), parent=dlg)
                    close_dialog()
                except Exception as e:
                    messagebox.showerror(self.tr("reset_err"), str(e), parent=dlg)

        ttk.Button(tab_advanced, text=self.tr("restore_default"), command=reset_defaults).pack(anchor="w")

    def _ensure_ai_loaded(self, pending=False):
        """按需加载 AI 模型。pending=True 表示加载完成后自动开始处理。"""
        if pending:
            self._pending_start = True
        if HAS_YOLO_SAM or self._ai_load_started:
            return
        self._ai_load_started = True
        try:
            self.status.configure(text=self.tr("ai_loading"))
        except Exception:
            pass
        threading.Thread(target=self._init_ai_bg, daemon=True).start()

    def _init_ai_bg(self):
        """后台线程：只碰文件系统和模型，绝不触碰任何 Tk 对象（崩溃根源）。"""
        try:
            all_models = glob.glob(os.path.join(_app_dir(), "*.pt")) + glob.glob(os.path.join(_app_dir(), "*.pth"))
            model_files = [os.path.basename(p) for p in all_models]
            yolo_files = [f for f in model_files if "sam" not in f.lower()]
            sam_files = [f for f in model_files if "sam" in f.lower()]

            pick_y = "yolov8s.pt" if "yolov8s.pt" in yolo_files else (yolo_files[0] if yolo_files else "")
            pick_s = "mobile_sam.pt" if "mobile_sam.pt" in sam_files else (sam_files[0] if sam_files else "")

            success, msg = init_ai(pick_y or "yolov8s.pt", pick_s or "mobile_sam.pt")
            self._ui_queue.put(("ai_init", bool(success), str(msg), pick_y, pick_s))
        except Exception as e:
            self._ui_queue.put(("ai_init", False, f"{type(e).__name__}: {e}", "", ""))

    def _reload_ai_models(self):
        if not self.ai_enabled.get(): return
        y_name = self.yolo_model_name.get()      # 主线程读 Tk 变量
        s_name = self.sam_model_name.get()

        self._ai_load_started = True
        real_y = extract_real_filename(y_name)
        real_s = extract_real_filename(s_name)
        self.status.configure(text=f"正在后台加载模型: {real_y} + {real_s}...")

        def task():
            try:
                success, msg = init_ai(y_name, s_name)
            except Exception as e:
                success, msg = False, f"{type(e).__name__}: {e}"
            self._ui_queue.put(("ai_reload", bool(success), str(msg), real_y, real_s))

        threading.Thread(target=task, daemon=True).start()

    def tr(self, key):
        return self.L.get(key, key)

    def _load_presets(self) -> dict:
        if not PRESET_FILE.exists(): return {}
        try:
            raw = json.loads(PRESET_FILE.read_text(encoding="utf-8"))
            return raw.get("presets", {}) if raw.get("__version__") == PRESET_VERSION else raw
        except Exception:
            return {}

    def _load_size_presets(self) -> dict:
        default_sizes = {
            "自由 (Free)": [0, 0],
            "1:1": [1, 1], "16:9": [16, 9], "9:16": [9, 16], "4:3": [4, 3], "3:4": [3, 4],
            "头像(500x500)": [500, 500], "手机壁纸(1080x1920)": [1080, 1920],
            "横屏封面(1920x1080)": [1920, 1080], "推荐(600x450)": [600, 450]
        }
        if not SIZE_PRESET_FILE.exists(): return default_sizes
        try:
            raw = json.loads(SIZE_PRESET_FILE.read_text(encoding="utf-8"))
            # 补全所有缺失的默认项
            for k, v in default_sizes.items():
                if k not in raw: raw[k] = v
            return raw if isinstance(raw, dict) else default_sizes
        except Exception:
            return default_sizes

    def save_size_presets(self):
        try:
            SIZE_PRESET_FILE.write_text(json.dumps(self.size_presets, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception as e:
            print("Save size failed:", e)

    def _save_presets(self):
        try:
            data = {"__version__": PRESET_VERSION, "presets": self.presets}
            PRESET_FILE.parent.mkdir(parents=True, exist_ok=True)
            PRESET_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception as e:
            messagebox.showwarning("Save Failed", str(e))

    def _save_feature_lib(self):
        save_data = []
        for item in LOADED_FEATURE_LIB:
            save_data.append({
                "name": item["name"],
                "des": item["des"].tolist() if item.get("des") is not None else [],
                "mask_data": item.get("mask_data", ""),
                "width": item["width"], "height": item["height"],
                "thumb": item.get("thumb", "")
            })
        FEATURE_LIB_FILE.write_text(json.dumps(save_data, indent=2), encoding="utf-8")

    def _build_style(self):
        style = ttk.Style(self)
        try: style.theme_use("clam")
        except tk.TclError: pass
        base = ("Microsoft YaHei UI", 10) if sys.platform == "win32" else ("Helvetica", 11)
        self._font = base
        
        if self.is_dark_mode:
            bg = "#1e1e1e"; fg = "#cccccc"; field_bg = "#2d2d2d"; border = "#3e3e3e"
            self.configure(bg=bg)
            style.configure(".", background=bg, foreground=fg, fieldbackground=field_bg, font=base)
            style.configure("TFrame", background=bg)
            style.configure("TLabel", background=bg, foreground=fg)
            style.configure("Title.TLabel", font=(base[0], 14, "bold"), foreground="#569cd6")
            style.configure("TButton", background="#3c3c3c", foreground=fg, bordercolor=border)
            style.map("TButton", background=[("active", "#505050"), ("disabled", "#2d2d2d")], foreground=[("disabled", "#666")])
            style.configure("TEntry", fieldbackground=field_bg, foreground=fg, insertcolor=fg)
            style.configure("TCombobox", fieldbackground=field_bg, foreground=fg, background=border)
            style.map("TCombobox", fieldbackground=[("readonly", field_bg)], foreground=[("readonly", fg)])
            style.configure("TLabelframe", background=bg, bordercolor=border)
            style.configure("TLabelframe.Label", background=bg, foreground="#569cd6")
            style.configure("Card.TLabelframe", background=bg)
            style.configure("Card.TLabelframe.Label", foreground="#569cd6")
            style.configure("TNotebook", background=bg, bordercolor=border)
            style.configure("TNotebook.Tab", background="#2d2d2d", foreground="#999")
            style.map("TNotebook.Tab", background=[("selected", bg)], foreground=[("selected", "#fff")])
            style.configure("Hint.TLabel", foreground="#888")
            style.configure("Go.TButton", font=(base[0], 11, "bold"), padding=(16, 8), background="#0e639c", foreground="white")
            style.map("Go.TButton", background=[("active", "#1177bb")])
            style.configure("Warn.TLabel", foreground="#f48771")
            style.configure("Ok.TLabel", foreground="#89d185")
            style.configure("TScrollbar", background="#3c3c3c", troughcolor=bg)
            style.configure("TRadiobutton", background=bg, foreground=fg)
            style.configure("TCheckbutton", background=bg, foreground=fg)
            
            # 强制覆盖原生 Listbox/Combobox 的弹出列表
            self.option_add("*TCombobox*Listbox.background", field_bg)
            self.option_add("*TCombobox*Listbox.foreground", fg)
        else:
            bg = "#f0f0f0"; fg = "#000000"; field_bg = "#ffffff"; border = "#cccccc"
            self.configure(bg=bg)
            style.configure(".", background=bg, foreground=fg, fieldbackground=field_bg, font=base)
            style.configure("TFrame", background=bg)
            style.configure("TLabel", background=bg, foreground=fg)
            style.configure("Title.TLabel", font=(base[0], 14, "bold"), foreground="#2563eb")
            style.configure("TButton", background="#e1e1e1", foreground=fg)
            style.map("TButton", background=[("active", "#d1d1d1")])
            style.configure("TEntry", fieldbackground=field_bg, foreground=fg, insertcolor=fg)
            style.configure("TCombobox", fieldbackground=field_bg, foreground=fg)
            style.configure("TLabelframe", background=bg, bordercolor=border)
            style.configure("TLabelframe.Label", background=bg, foreground="#2563eb")
            style.configure("Card.TLabelframe", background=bg)
            style.configure("Card.TLabelframe.Label", foreground="#2563eb")
            style.configure("TNotebook", background=bg)
            style.configure("TNotebook.Tab", background="#e1e1e1", foreground="#000")
            style.map("TNotebook.Tab", background=[("selected", bg)])
            style.configure("Hint.TLabel", foreground="#4b5563")
            style.configure("Go.TButton", font=(base[0], 11, "bold"), padding=(16, 8))
            style.configure("Warn.TLabel", foreground="#dc2626")
            style.configure("Ok.TLabel", foreground="#16a34a")
            style.configure("TScrollbar", background="#e1e1e1", troughcolor=bg)
            style.configure("TRadiobutton", background=bg, foreground=fg)
            style.configure("TCheckbutton", background=bg, foreground=fg)

            # 恢复原生 Listbox/Combobox 的弹出列表
            self.option_add("*TCombobox*Listbox.background", field_bg)
            self.option_add("*TCombobox*Listbox.foreground", fg)

    def _toggle_theme(self):
        self._apply_theme_from_settings(None, not self.is_dark_mode)

    def _apply_theme_from_settings(self, dlg=None, is_dark=None):
        """切换主题并重建界面。dlg 为需要保留的设置窗口（可为 None/self）。"""
        if is_dark is None:
            is_dark = not self.is_dark_mode
        is_dark = bool(is_dark)
        if self.is_dark_mode == is_dark:
            return
        self.is_dark_mode = is_dark
        self._build_style()

        # 只重建主窗口内容，保留打开着的设置对话框
        keep = dlg if (dlg is not None and dlg is not self) else None
        for w in list(self.winfo_children()):
            if w is keep: continue
            try: w.destroy()
            except Exception: pass

        self._build_ui()
        self._refresh_file_count()
        self._invalidate_preview()

        if keep is not None:
            try:
                if keep.winfo_exists():
                    keep.configure(bg="#1e1e1e" if self.is_dark_mode else "#f0f0f0")
            except Exception: pass

    def _build_ui(self):
        try: self.unbind_all("<MouseWheel>")
        except Exception: pass
        main_frame = ttk.Frame(self, padding=10)
        main_frame.pack(fill="both", expand=True)

        header = ttk.Frame(main_frame); header.pack(fill="x", pady=(0, 8))
        ttk.Label(header, text=self.tr("title"), style="Title.TLabel").pack(side="left")
        ttk.Label(header, text=self.tr("subtitle"), style="Hint.TLabel").pack(side="left", padx=10)

        # 设置与主题按钮
        theme_btn = ttk.Button(header, text="🌙" if not self.is_dark_mode else "☀️", width=3, command=self._toggle_theme)
        theme_btn.pack(side="right", padx=5)
        
        settings_btn = ttk.Button(header, text="⚙️", width=3, command=self._open_settings)
        settings_btn.pack(side="right", padx=5)

        lang_names = {"zh": "中文", "en": "English", "vi": "Tiếng Việt"}
        lang_cb = ttk.Combobox(header, values=list(lang_names.values()), width=12, state="readonly")
        lang_cb.set(lang_names[self.lang_code])
        lang_cb.bind("<<ComboboxSelected>>",
                     lambda e: self._switch_lang(list(lang_names.keys())[lang_cb.current()]))
        lang_cb.pack(side="right")

        self.paned = ttk.PanedWindow(main_frame, orient=tk.HORIZONTAL)
        self.paned.pack(fill="both", expand=True)

        self.left_frame = ttk.Frame(self.paned)
        self.paned.add(self.left_frame, weight=3)
        self.right_frame = ttk.Frame(self.paned)
        self.paned.add(self.right_frame, weight=5)

        self._build_left(self.left_frame)
        self._build_right(self.right_frame)
        self._build_bottom(main_frame)

        self._update_ai_state()
        self._update_out_widgets()
        self._update_queue_label()
        self._update_ref_count_label()

    def _switch_lang(self, code):
        if code == self.lang_code: return
        self.lang_code = code
        self.L = LANG[code]
        self._relocalize_labels()
        self.title(self.L["title"])
        for w in self.winfo_children(): w.destroy()
        self._build_ui(); self._refresh_file_count(); self._update_queue_label()
        self._update_ref_count_label(); self._invalidate_preview()

    def _build_left(self, parent):
        left_paned = ttk.PanedWindow(parent, orient=tk.VERTICAL)
        left_paned.pack(fill="both", expand=True)
        top_frame = ttk.Frame(left_paned); left_paned.add(top_frame, weight=4)
        bottom_frame = ttk.Frame(left_paned, padding=(0, 8, 0, 0)); left_paned.add(bottom_frame, weight=1)

        self.nb = ttk.Notebook(top_frame); self.nb.pack(fill="both", expand=True)
        tab_basic = ttk.Frame(self.nb); tab_crop = ttk.Frame(self.nb)
        tab_ai = ttk.Frame(self.nb); tab_enhance = ttk.Frame(self.nb); tab_out = ttk.Frame(self.nb)

        self.nb.add(tab_basic, text=self.tr("tab_basic")); self.nb.add(tab_crop, text=self.tr("tab_crop"))
        self.nb.add(tab_ai, text=self.tr("tab_ai")); self.nb.add(tab_enhance, text=self.tr("tab_enhance"))
        self.nb.add(tab_out, text=self.tr("tab_out"))

        self._build_basic_tab(self._create_scrollable(tab_basic))
        self._build_crop_tab(self._create_scrollable(tab_crop))
        self._build_ai_tab(self._create_scrollable(tab_ai))
        self._build_enhance_tab(self._create_scrollable(tab_enhance))
        self._build_out_tab(self._create_scrollable(tab_out))
        self._build_queue_panel(bottom_frame)

    def _build_queue_panel(self, parent):
        box = ttk.Labelframe(parent, text=self.tr("crop_manual"), style="Card.TLabelframe")
        box.pack(fill="both", expand=True)

        self.lbl_queue = ttk.Label(box, text=self.tr("queue_empty"), style="Hint.TLabel")
        self.lbl_queue.pack(anchor="w", pady=(0, 4))

        row = ttk.Frame(box); row.pack(fill="x")
        self.btn_manual_draw = ttk.Button(row, text=self.tr("crop_draw"), command=self.open_manual_crop)
        self.btn_manual_draw.pack(side="left", fill="x", expand=True, padx=1)
        self.btn_manual_all = ttk.Button(row, text=self.tr("crop_apply_all"), command=self.apply_manual_to_all)
        self.btn_manual_all.pack(side="left", fill="x", expand=True, padx=1)

        row2 = ttk.Frame(box); row2.pack(fill="x", pady=(4, 0))
        self.btn_manual_queue = ttk.Button(row2, text=self.tr("crop_queue"), command=self.open_manual_queue)
        self.btn_manual_queue.pack(side="left", fill="x", expand=True, padx=1)
        self.btn_manual_clear = ttk.Button(row2, text=self.tr("crop_clear"), command=self.clear_manual_queue)
        self.btn_manual_clear.pack(side="left", fill="x", expand=True, padx=1)

    def _create_scrollable(self, parent):
        canvas = tk.Canvas(parent, highlightthickness=0, bg="#1e1e1e" if self.is_dark_mode else "#f0f0f0")
        scrollbar = ttk.Scrollbar(parent, orient="vertical", command=canvas.yview)
        inner = ttk.Frame(canvas, padding=8)

        def on_frame_configure(event):
            canvas.configure(scrollregion=canvas.bbox("all"))
            canvas.itemconfig(canvas_window, width=event.width)

        def on_canvas_configure(event): canvas.itemconfig(canvas_window, width=event.width)

        canvas_window = canvas.create_window((0, 0), window=inner, anchor="nw")
        inner.bind("<Configure>", on_frame_configure); canvas.bind("<Configure>", on_canvas_configure)
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.pack(side="left", fill="both", expand=True); scrollbar.pack(side="right", fill="y")

        def _on_mousewheel(event):
            first, last = canvas.yview()
            if last - first >= 0.999:      # 内容不足一屏，无需滚动
                return
            canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

        def _bind_wheel(_e=None): canvas.bind_all("<MouseWheel>", _on_mousewheel)
        def _unbind_wheel(_e=None): canvas.unbind_all("<MouseWheel>")

        canvas.bind("<Enter>", _bind_wheel, add="+")
        canvas.bind("<Leave>", _unbind_wheel, add="+")
        inner.bind("<Enter>", _bind_wheel, add="+")
        return inner

    def _build_basic_tab(self, parent):
        box = ttk.Labelframe(parent, text=self.tr("final_size"), style="Card.TLabelframe")
        box.pack(fill="x", pady=(0, 6))
        row = ttk.Frame(box); row.pack(fill="x")
        ttk.Label(row, text=self.tr("final_size")).pack(side="left")
        fs_cb = ttk.Combobox(row, textvariable=self.final_size, width=18, values=[self.tr("original"), "800x800", "1080x1080", "1920x1080", "600x800", "50%"])
        fs_cb.pack(side="left", padx=4); self.final_size.trace_add("write", lambda *a: self._invalidate_preview())
        ttk.Label(box, text=self.tr("final_size_hint"), style="Hint.TLabel", wraplength=450).pack(anchor="w", pady=(2, 0))

        # 新增：全局策略与框线显示
        box_strat = ttk.Frame(parent); box_strat.pack(fill="x", pady=4)
        ttk.Label(box_strat, text=self.tr("ai_crop_strategy")).pack(side="left")
        strategies = ["tight", "max", "inner", "thirds", "pad"]
        strat_keys = [self.tr("strat_tight"), self.tr("strat_max"), self.tr("strat_inner"), self.tr("strat_thirds"), self.tr("strat_pad")]
        self.strat_cb = ttk.Combobox(box_strat, values=strat_keys, width=18, state="readonly")
        self.strat_cb.pack(side="left", padx=4)
        try: self.strat_cb.current(strategies.index(self.ai_crop_strategy.get()))
        except ValueError: self.strat_cb.current(0)
        self.strat_cb.bind("<<ComboboxSelected>>", lambda e: (self.ai_crop_strategy.set(strategies[self.strat_cb.current()]), self._invalidate_preview()))

        box_show = ttk.Frame(parent); box_show.pack(fill="x", pady=4)
        ttk.Checkbutton(box_show, text=self.tr("show_box_global"), variable=self.show_box_global, command=self._invalidate_preview).pack(side="left")

        box = ttk.Labelframe(parent, text=self.tr("folder"), style="Card.TLabelframe"); box.pack(fill="x", pady=(0, 6))
        row = ttk.Frame(box); row.pack(fill="x")
        ttk.Entry(row, textvariable=self.folder).pack(side="left", fill="x", expand=True)
        ttk.Button(row, text=self.tr("browse"), width=7, command=self.pick_folder).pack(side="left", padx=4)
        ttk.Checkbutton(box, text=self.tr("recursive"), variable=self.recursive, command=self._refresh_file_count).pack(anchor="w")
        self.lbl_count = ttk.Label(box, text="", style="Hint.TLabel"); self.lbl_count.pack(anchor="w")

        box = ttk.Labelframe(parent, text=self.tr("rotate"), style="Card.TLabelframe"); box.pack(fill="x", pady=(0, 6))
        row = ttk.Frame(box); row.pack(fill="x")
        ttk.Label(row, text=self.tr("angle")).pack(side="left")
        cb = ttk.Combobox(row, textvariable=self.rotate, width=5, values=["0", "90", "180", "270", "45", "-90", "15", "30"])
        cb.pack(side="left", padx=4); cb.bind("<<ComboboxSelected>>", lambda e: self._invalidate_preview())
        self.rotate.trace_add("write", lambda *a: self._invalidate_preview())
        ttk.Label(row, text=self.tr("bg")).pack(side="left", padx=(10, 0))
        bg_cb = ttk.Combobox(row, textvariable=self.fill, width=10, values=["white", "black", "transparent"])
        bg_cb.pack(side="left", padx=4); bg_cb.bind("<<ComboboxSelected>>", lambda e: self._invalidate_preview())
        self.fill.trace_add("write", lambda *a: self._invalidate_preview())
        row = ttk.Frame(box); row.pack(fill="x", pady=(4, 0))
        ttk.Label(row, text=self.tr("flip")).pack(side="left")
        for t, v in [(self.tr("flip_none"), ""), (self.tr("flip_h"), "h"), (self.tr("flip_v"), "v"), (self.tr("flip_hv"), "hv")]:
            ttk.Radiobutton(row, text=t, value=v, variable=self.flip, command=self._invalidate_preview).pack(side="left", padx=2)

        box = ttk.Labelframe(parent, text=self.tr("scale"), style="Card.TLabelframe"); box.pack(fill="x", pady=(0, 6))
        ttk.Checkbutton(box, text=self.tr("enable"), variable=self.scale_enabled, command=self._invalidate_preview).pack(anchor="w")
        row = ttk.Frame(box); row.pack(fill="x", pady=(4, 0))
        cb2 = ttk.Combobox(row, textvariable=self.scale, width=26, values=["fit:1920x1920", "cover:1920x1080", "1920x1080", "0.5", "0.25", "2", "longedge:1920", "shortedge:1080", "percent:50"])
        cb2.pack(side="left", fill="x", expand=True); cb2.bind("<<ComboboxSelected>>", lambda e: self._invalidate_preview())
        self.scale.trace_add("write", lambda *a: self._invalidate_preview())
        ttk.Label(box, text=self.tr("scale_hint"), style="Hint.TLabel", wraplength=450).pack(anchor="w", pady=(2, 0))

        ttk.Checkbutton(parent, text=self.tr("auto_contrast"), variable=self.auto_contrast, command=self._invalidate_preview).pack(anchor="w", pady=6)

        box = ttk.Labelframe(parent, text=self.tr("advanced_opt"), style="Card.TLabelframe"); box.pack(fill="x")
        row = ttk.Frame(box); row.pack(fill="x")
        ttk.Label(row, text=self.tr("resample")).pack(side="left")
        rscb = ttk.Combobox(row, textvariable=self.resample_name, width=10, state="readonly", values=list(_RESAMPLE))
        rscb.pack(side="left", padx=6); rscb.bind("<<ComboboxSelected>>", lambda e: self._invalidate_preview())
        ttk.Label(row, text=self.tr("workers")).pack(side="left", padx=(10, 0))
        ttk.Spinbox(row, from_=1, to=16, textvariable=self.workers, width=5).pack(side="left")

    def _build_crop_tab(self, parent):
        box = ttk.Labelframe(parent, text=self.tr("crop_unified"), style="Card.TLabelframe")
        box.pack(fill="x", pady=(0, 6))
        ttk.Checkbutton(box, text=self.tr("crop_enable"), variable=self.crop_enabled, command=self._invalidate_preview).pack(anchor="w")
        self.crop_entry = ttk.Entry(box, textvariable=self.crop); self.crop_entry.pack(fill="x", pady=(4, 0))
        self.crop.trace_add("write", lambda *a: (self._validate_crop(), self._invalidate_preview()))
        ttk.Label(box, text=self.tr("crop_hint"), style="Hint.TLabel").pack(anchor="w", pady=(2, 0))
        ttk.Label(box, text=self.tr("crop_examples"), style="Hint.TLabel", foreground="#0284c7").pack(anchor="w", pady=4)
        self.lbl_crop_status = ttk.Label(box, text="", style="Hint.TLabel", wraplength=450)
        self.lbl_crop_status.pack(anchor="w")

        btn_frame = ttk.Frame(box); btn_frame.pack(fill="x", pady=(4, 0))
        row1 = ttk.Frame(btn_frame); row1.pack(fill="x", pady=(0, 2))
        b1 = ttk.Button(row1, text=self.tr("btn_center"), command=lambda: self._insert_crop("center:")); b1.pack(side="left", fill="x", expand=True, padx=1)
        b2 = ttk.Button(row1, text=self.tr("btn_ratio"), command=lambda: self._insert_crop("ratio:16:9")); b2.pack(side="left", fill="x", expand=True, padx=1)
        b3 = ttk.Button(row1, text=self.tr("btn_pixel"), command=lambda: self._insert_crop("box:")); b3.pack(side="left", fill="x", expand=True, padx=1)
        row2 = ttk.Frame(btn_frame); row2.pack(fill="x")
        b4 = ttk.Button(row2, text=self.tr("btn_pct"), command=lambda: self._insert_crop("percent:")); b4.pack(side="left", fill="x", expand=True, padx=1)
        b5 = ttk.Button(row2, text=self.tr("btn_margin"), command=self.open_margin_dialog); b5.pack(side="left", fill="x", expand=True, padx=1)

        box = ttk.Labelframe(parent, text=self.tr("presets"), style="Card.TLabelframe"); box.pack(fill="x")
        row = ttk.Frame(box); row.pack(fill="x")
        self.preset_cb = ttk.Combobox(row, values=list(self.presets), state="readonly")
        self.preset_cb.pack(side="left", fill="x", expand=True)
        ttk.Button(row, text="⬆", width=3, command=self.move_preset_up).pack(side="left", padx=1)
        ttk.Button(row, text="⬇", width=3, command=self.move_preset_down).pack(side="left", padx=1)
        ttk.Button(row, text=self.tr("preset_apply"), width=6, command=self.load_preset).pack(side="left", padx=2)
        ttk.Button(row, text=self.tr("preset_del"), width=6, command=self.delete_preset).pack(side="left")
        row = ttk.Frame(box); row.pack(fill="x", pady=(4, 0))
        ttk.Button(row, text=self.tr("preset_save"), command=self.save_preset).pack(side="left", fill="x", expand=True, padx=1)
        ttk.Button(row, text=self.tr("preset_import"), command=self.import_presets).pack(side="left", fill="x", expand=True, padx=1)
        ttk.Button(row, text=self.tr("preset_export"), command=self.export_presets).pack(side="left", fill="x", expand=True, padx=1)

    def open_margin_dialog(self):
        dlg = MarginDialog(self, self.tr("btn_margin_title"), self.L)
        if hasattr(dlg, 'result') and dlg.result:
            self.crop.set(dlg.result); self.crop_enabled.set(True); self._invalidate_preview()

    def _build_ai_tab(self, parent):
        box = ttk.Labelframe(parent, text=self.tr("tab_ai"), style="Card.TLabelframe")
        box.pack(fill="x", pady=(0, 6))

        ttk.Label(box, text=self.tr("ai_warn"), foreground="#dc2626").pack(anchor="w", pady=(0, 6))
        ttk.Checkbutton(box, text=self.tr("ai_enable"), variable=self.ai_enabled, command=self._update_ai_state).pack(anchor="w")
        
        box_model = ttk.Labelframe(box, text=self.tr("model_combo"), padding=4)
        box_model.pack(fill="x", pady=(6, 6))
        row_y = ttk.Frame(box_model); row_y.pack(fill="x", pady=2)
        ttk.Label(row_y, text=self.tr("yolo_label"), width=18).pack(side="left")
        all_models = glob.glob(os.path.join(_app_dir(), "*.pt")) + glob.glob(os.path.join(_app_dir(), "*.pth"))
        model_files = [os.path.basename(p) for p in all_models]
        yolo_files = [f for f in model_files if "sam" not in f.lower()] or ["yolov8n.pt"]
        yolo_display = [f"{f} ({self.tr('yolo_n' if f=='yolov8n.pt' else 'yolo_s' if f=='yolov8s.pt' else 'yolo_m' if f=='yolov8m.pt' else 'yolo_l' if f=='yolov8l.pt' else 'yolo_s')})" for f in yolo_files]
        self.yolo_cb = ttk.Combobox(row_y, textvariable=self.yolo_model_name, values=yolo_display, state="readonly", width=28)
        self.yolo_cb.pack(side="left", padx=4); self.yolo_cb.bind("<<ComboboxSelected>>", lambda e: self._reload_ai_models())
        row_s = ttk.Frame(box_model); row_s.pack(fill="x", pady=2)
        ttk.Label(row_s, text=self.tr("sam_label"), width=18).pack(side="left")
        sam_files = [f for f in model_files if "sam" in f.lower()] or ["mobile_sam.pt"]
        sam_display = [f"{f} ({self.tr('sam_vit_b' if f.endswith('.pth') else 'sam_mobile')})" for f in sam_files]
        self.sam_cb = ttk.Combobox(row_s, textvariable=self.sam_model_name, values=sam_display, state="readonly", width=28)
        self.sam_cb.pack(side="left", padx=4); self.sam_cb.bind("<<ComboboxSelected>>", lambda e: self._reload_ai_models())

        row = ttk.Frame(box); row.pack(fill="x", pady=(6, 0))
        ttk.Label(row, text=self.tr("ai_engine")).pack(side="left")
        self.engine_cb = ttk.Combobox(row, textvariable=self.ai_engine, width=26, state="readonly", values=["yolo", "lib", "color", "contour", "grabcut", "center"])
        self.engine_cb.pack(side="left", padx=4); self.engine_cb.bind("<<ComboboxSelected>>", lambda e: self._update_engine_text())

        self.lbl_engine_desc = ttk.Label(box, text="", style="Hint.TLabel", wraplength=450); self.lbl_engine_desc.pack(anchor="w", pady=(2, 6))

        row_top = ttk.Frame(box); row_top.pack(fill="x", pady=(2, 8))
        ttk.Button(row_top, text=self.tr("ai_use_box"), command=self.apply_smart_box_to_manual).pack(side="left", padx=10)

        box_tune = ttk.Labelframe(box, text=self.tr("ai_box_tuning"), padding=4); box_tune.pack(fill="x", pady=(4, 0))
        row_t = ttk.Frame(box_tune); row_t.pack(fill="x", pady=2)
        ttk.Label(row_t, text=self.tr("ai_scale")).pack(side="left")
        ttk.Spinbox(row_t, from_=-50, to=100, textvariable=self.ai_scale, width=6, command=self._invalidate_preview).pack(side="left", padx=4)
        self.ai_scale.trace_add("write", lambda *a: self._invalidate_preview()); ttk.Label(row_t, text="%").pack(side="left")
        row_tx = ttk.Frame(box_tune); row_tx.pack(fill="x", pady=2)
        ttk.Label(row_tx, text=self.tr("ai_offset_x")).pack(side="left")
        ttk.Entry(row_tx, textvariable=self.ai_offset_x, width=8).pack(side="left", padx=4)
        self.ai_offset_x.trace_add("write", lambda *a: self._invalidate_preview()); ttk.Label(row_tx, text="(50 / 10%)").pack(side="left")
        row_ty = ttk.Frame(box_tune); row_ty.pack(fill="x", pady=2)
        ttk.Label(row_ty, text=self.tr("ai_offset_y")).pack(side="left")
        ttk.Entry(row_ty, textvariable=self.ai_offset_y, width=8).pack(side="left", padx=4)
        self.ai_offset_y.trace_add("write", lambda *a: self._invalidate_preview()); ttk.Label(row_ty, text="(50 / 10%)").pack(side="left")

        row_fix = ttk.Frame(box_tune); row_fix.pack(fill="x", pady=(6, 0))
        ttk.Checkbutton(row_fix, text=self.tr("ai_fix_shape"), variable=self.ai_fix_shape, command=self._invalidate_preview).pack(side="left")
        row_fix2 = ttk.Frame(box_tune); row_fix2.pack(fill="x", pady=2)
        ttk.Label(row_fix2, text=self.tr("ai_box_shape")).pack(side="left")
        ttk.Entry(row_fix2, textvariable=self.ai_box_shape, width=12).pack(side="left", padx=4)
        self.ai_box_shape.trace_add("write", lambda *a: self._invalidate_preview())

        box_safe = ttk.Labelframe(box, text=self.tr("ai_safe_fallback"), padding=4); box_safe.pack(fill="x", pady=(8, 0))
        row_c = ttk.Frame(box_safe); row_c.pack(fill="x", pady=2)
        ttk.Label(row_c, text=self.tr("ai_center_size")).pack(side="left")
        cs_entry = ttk.Combobox(row_c, textvariable=self.ai_center_size, width=12, values=["60%", "70%x50%", "800x800", "600x600", "500x500"])
        cs_entry.pack(side="left", padx=4); self.ai_center_size.trace_add("write", lambda *a: self._invalidate_preview())

        box2 = ttk.Labelframe(parent, text=self.tr("ai_ref_crop"), style="Card.TLabelframe"); box2.pack(fill="x", pady=(0, 6))
        row = ttk.Frame(box2); row.pack(fill="x")
        ttk.Button(row, text=self.tr("ai_ref_btn"), command=self.extract_current_feature).pack(side="left", fill="x", expand=True, padx=1)
        ttk.Button(row, text=self.tr("ai_ref_manage"), command=lambda: FeatureLibDialog(self, self.L)).pack(side="left", fill="x", expand=True, padx=1)
        ttk.Button(row, text=self.tr("ai_ref_clear"), command=self.clear_feature_lib).pack(side="left", fill="x", expand=True, padx=1)
        row2 = ttk.Frame(box2); row2.pack(fill="x", pady=2)
        self.lbl_ref_count = ttk.Label(row2, text=self.tr("ai_ref_count").format(n=len(LOADED_FEATURE_LIB)), style="Hint.TLabel")
        self.lbl_ref_count.pack(side="left", padx=0)

        ttk.Checkbutton(box, text=self.tr("ai_review"), variable=self.ai_review).pack(anchor="w", pady=(10, 0))
        ttk.Checkbutton(box, text=self.tr("ai_enhance"), variable=self.ai_enhance, command=self._invalidate_preview).pack(anchor="w", pady=(10, 0))
        self._update_engine_text()

    def _update_engine_text(self):
        eng = self.ai_engine.get()
        if eng == "yolo": self.lbl_engine_desc.configure(text=self.tr("engine_yolo") if HAS_YOLO_SAM else self.tr("ai_yolo_missing"))
        elif eng == "lib": self.lbl_engine_desc.configure(text=self.tr("engine_lib"))
        elif eng == "color": self.lbl_engine_desc.configure(text=self.tr("engine_color"))
        elif eng == "contour": self.lbl_engine_desc.configure(text=self.tr("engine_contour"))
        elif eng == "grabcut": self.lbl_engine_desc.configure(text=self.tr("engine_grabcut"))
        else: self.lbl_engine_desc.configure(text=self.tr("engine_center"))
        self._invalidate_preview()

    def _update_ref_count_label(self):
        if hasattr(self, 'lbl_ref_count'): self.lbl_ref_count.configure(text=self.tr("ai_ref_count").format(n=len(LOADED_FEATURE_LIB)))

    def extract_current_feature(self):
        if not self.files: return
        if not HAS_CV2: messagebox.showwarning(self.tr("warn_title"), self.tr("extract_need_cv2")); return
        path = self.files[self.preview_idx]; img = self._load_for_preview(path)
        dlg = CropDialog(self, img, self.tr("extract_title"), self.L, self.size_presets, self.last_crop_state)
        self.wait_window(dlg)
        if not dlg.result: return
        x1, y1, x2, y2 = dlg.result["box"]; roi = img.crop((x1, y1, x2, y2))
        cv_roi = cv2.cvtColor(np.array(roi.convert("RGB")), cv2.COLOR_RGB2BGR); gray = cv2.cvtColor(cv_roi, cv2.COLOR_BGR2GRAY)
        orb = cv2.ORB_create(nfeatures=1000); _, des = orb.detectAndCompute(gray, None)
        thumb_img = roi.copy(); thumb_img.thumbnail((150, 150))
        buffered = io.BytesIO(); thumb_img.save(buffered, format="PNG")
        thumb_b64 = base64.b64encode(buffered.getvalue()).decode("utf-8")
        
        new_item = {"name": f"feature_{len(LOADED_FEATURE_LIB) + 1}", "des": des if des is not None and len(des) > 0 else None, "width": roi.width, "height": roi.height, "thumb": thumb_b64}
        LOADED_FEATURE_LIB.append(new_item); self._save_feature_lib(); self._update_ref_count_label()
        messagebox.showinfo(self.tr("extract_ok"), self.tr("extract_ok_msg").format(n=len(LOADED_FEATURE_LIB)))

    def clear_feature_lib(self):
        if messagebox.askyesno(self.tr("clear_lib_title"), self.tr("clear_lib_q")):
            LOADED_FEATURE_LIB.clear(); self._save_feature_lib(); self._update_ref_count_label(); self._invalidate_preview()

    def _apply_crop_dialog_result(self, dlg_result, path_str, apply_all=False):
        scheme = CropScheme.from_crop_result(dlg_result, dlg_result["strategy"])
        if path_str not in self.file_overrides: self.file_overrides[path_str] = {}
        ov = self.file_overrides[path_str]
        base_rot = ov.get("rotate", 0); ov["rotate"] = (base_rot + dlg_result.get("rotate_angle", 0)) % 360
        base_flip = ov.get("flip", ""); new_flip = dlg_result.get("flip_state", "")
        if new_flip:
            if "h" in new_flip: ov["flip"] = "" if "h" in base_flip else ("hv" if "v" in base_flip else "h")
            elif "v" in new_flip: ov["flip"] = "" if "v" in base_flip else ("hv" if "h" in base_flip else "v")

        if apply_all:
            self.global_scheme = scheme; self.manual_queue.clear()
            self._update_queue_label(); self._invalidate_preview(); messagebox.showinfo(self.tr("apply_all_ok"), self.tr("apply_one_msg"))
        else:
            self.manual_queue[path_str] = scheme
            self._update_queue_label(); self._invalidate_preview()

    def apply_smart_box_to_manual(self):
        if not self.files: return
        path = self.files[self.preview_idx]; img = self._load_for_preview(path)
        box, status, conf = get_smart_box(img, self.ai_engine.get())

        if box is None:
            w, h = img.size
            bw, bh = parse_center_size(self.ai_center_size.get(), w, h)
            cx, cy = w // 2, h // 2
            box = (cx - bw // 2, cy - bh // 2, cx + bw // 2, cy + bh // 2)
            messagebox.showinfo(self.tr("warn_title"), self.tr("smart_no_box"))
        else:
            if self.ai_fix_shape.get() and self.ai_box_shape.get().strip(): box = reshape_box(box, self.ai_box_shape.get(), img.width, img.height)
            sc = self.ai_scale.get()
            if sc != 0:
                x1, y1, x2, y2 = box; bw, bh = x2 - x1, y2 - y1; cx, cy = x1 + bw / 2, y1 + bh / 2
                nw, nh = bw * (1 + sc / 100), bh * (1 + sc / 100)
                box = (max(0, int(cx - nw / 2)), max(0, int(cy - nh / 2)), min(img.width, int(cx + nw / 2)), min(img.height, int(cy + nh / 2)))

        dlg = CropDialog(self, img, f"Crop - {path.name}", self.L, self.size_presets, self.last_crop_state)
        dlg.box = list(map(int, box)); dlg._update_coords(); dlg._redraw()
        self.wait_window(dlg)
        if dlg.result:
            self.last_crop_state = {"aspect_ratio": dlg.aspect_ratio, "lock_ratio": dlg.lock_var.get(), "force_var": dlg.force_var.get(), "target_force_size": dlg.target_force_size, "quick_size": dlg.quick_size_var.get()}
            self._apply_crop_dialog_result(dlg.result, str(path), apply_all=False)

    def _build_enhance_tab(self, parent):
        box = ttk.Labelframe(parent, text=self.tr("adjust_title"), style="Card.TLabelframe"); box.pack(fill="x", pady=(0, 6))
        self._add_slider(box, self.tr("brightness"), self.brightness, 0.0, 2.0)
        self._add_slider(box, self.tr("contrast"), self.contrast, 0.0, 2.0)
        self._add_slider(box, self.tr("saturation"), self.saturation, 0.0, 2.0)
        ttk.Checkbutton(box, text=self.tr("auto_wb"), variable=self.auto_wb, command=self._invalidate_preview).pack(anchor="w", pady=4)

        box = ttk.Labelframe(parent, text=self.tr("border_title"), style="Card.TLabelframe"); box.pack(fill="x", pady=(0, 6))
        row = ttk.Frame(box); row.pack(fill="x")
        ttk.Checkbutton(row, text=self.tr("border_enable"), variable=self.border_enabled, command=self._invalidate_preview).pack(side="left")
        ttk.Label(row, text=self.tr("border_size")).pack(side="left", padx=(10, 0))
        ttk.Spinbox(row, from_=1, to=500, textvariable=self.border_size, width=6, command=self._invalidate_preview).pack(side="left", padx=4)
        self.border_size.trace_add("write", lambda *a: self._invalidate_preview())
        ttk.Label(row, text=self.tr("border_color")).pack(side="left", padx=(10, 0))
        bc_cb = ttk.Combobox(row, textvariable=self.border_color, width=12, values=["white", "black", "#f3f4f6", "#e5e7eb"])
        bc_cb.pack(side="left"); bc_cb.bind("<<ComboboxSelected>>", lambda e: self._invalidate_preview())
        self.border_color.trace_add("write", lambda *a: self._invalidate_preview())

        row2 = ttk.Frame(box); row2.pack(fill="x", pady=(4, 0))
        ttk.Checkbutton(row2, text=self.tr("radius_enable"), variable=self.radius_enabled, command=self._invalidate_preview).pack(side="left")
        ttk.Label(row2, text=self.tr("radius_size")).pack(side="left", padx=(10, 0))
        ttk.Spinbox(row2, from_=1, to=500, textvariable=self.radius_size, width=6, command=self._invalidate_preview).pack(side="left", padx=4)
        self.radius_size.trace_add("write", lambda *a: self._invalidate_preview())

        box = ttk.Labelframe(parent, text=self.tr("watermark_title"), style="Card.TLabelframe"); box.pack(fill="x")
        ttk.Checkbutton(box, text=self.tr("wm_enable"), variable=self.wm_enabled, command=self._invalidate_preview).pack(anchor="w")
        row = ttk.Frame(box); row.pack(fill="x", pady=(4, 0))
        ttk.Label(row, text=self.tr("wm_text")).pack(side="left")
        ttk.Entry(row, textvariable=self.wm_text).pack(side="left", fill="x", expand=True, padx=4)
        self.wm_text.trace_add("write", lambda *a: self._invalidate_preview())
        row = ttk.Frame(box); row.pack(fill="x", pady=(4, 0))
        ttk.Label(row, text=self.tr("wm_pos")).pack(side="left")
        pos_map = {"bottom-right": "右下", "bottom-left": "左下", "top-right": "右上", "top-left": "左上", "center": "居中"}
        wp_cb = ttk.Combobox(row, textvariable=self.wm_pos, width=12, state="readonly", values=list(pos_map.keys()))
        wp_cb.pack(side="left", padx=4); wp_cb.bind("<<ComboboxSelected>>", lambda e: self._invalidate_preview())
        self.wm_pos.trace_add("write", lambda *a: self._invalidate_preview())
        ttk.Label(row, text=self.tr("wm_size")).pack(side="left", padx=(10, 0))
        ttk.Spinbox(row, from_=10, to=200, textvariable=self.wm_size, width=5, command=self._invalidate_preview).pack(side="left")
        self.wm_size.trace_add("write", lambda *a: self._invalidate_preview())
        row = ttk.Frame(box); row.pack(fill="x", pady=(8, 0))
        ttk.Label(row, text=self.tr("wm_opacity")).pack(side="left")
        ttk.Scale(row, from_=0, to=255, variable=self.wm_opacity, orient="horizontal", command=lambda e: self._invalidate_preview()).pack(side="left", fill="x", expand=True, padx=4)
        self.wm_opacity.trace_add("write", lambda *a: self._invalidate_preview())

    def _add_slider(self, parent, label, var, from_, to):
        row = ttk.Frame(parent); row.pack(fill="x", pady=2)
        ttk.Label(row, text=label, width=6).pack(side="left")
        ttk.Scale(row, from_=from_, to=to, variable=var, orient="horizontal", command=lambda e: self._invalidate_preview()).pack(side="left", fill="x", expand=True, padx=4)

    def _build_out_tab(self, parent):
        box = ttk.Labelframe(parent, text=self.tr("out_location"), style="Card.TLabelframe"); box.pack(fill="x", pady=(0, 6))
        ttk.Radiobutton(box, text=self.tr("out_overwrite"), variable=self.out_mode, value="overwrite", command=self._update_out_widgets).pack(anchor="w")
        ttk.Checkbutton(box, text=self.tr("backup_enable"), variable=self.make_backup, command=self._update_out_widgets).pack(anchor="w", padx=20)
        row = ttk.Frame(box); row.pack(fill="x", padx=20, pady=(4, 4))
        ttk.Label(row, text=self.tr("backup_custom"), width=14).pack(side="left")
        self.bak_entry = ttk.Entry(row, textvariable=self.backup_dir)
        self.bak_entry.pack(side="left", fill="x", expand=True, padx=2)
        self.bak_btn = ttk.Button(row, text=self.tr("browse"), width=6, command=self.pick_backup_dir)
        self.bak_btn.pack(side="left")

        ttk.Radiobutton(box, text=self.tr("out_newdir"), variable=self.out_mode, value="newdir", command=self._update_out_widgets).pack(anchor="w")
        row = ttk.Frame(box); row.pack(fill="x", padx=20, pady=(4, 4))
        ttk.Label(row, text=self.tr("out_dir_label"), width=14).pack(side="left")
        self.out_entry = ttk.Entry(row, textvariable=self.out_dir)
        self.out_entry.pack(side="left", fill="x", expand=True, padx=2)
        self.out_btn = ttk.Button(row, text=self.tr("browse"), width=6, command=self.pick_out_dir)
        self.out_btn.pack(side="left")

        box = ttk.Labelframe(parent, text=self.tr("quality_title"), style="Card.TLabelframe"); box.pack(fill="x", pady=(0, 6))
        row = ttk.Frame(box); row.pack(fill="x")
        ttk.Label(row, text=self.tr("quality_hint")).pack(side="left")
        q_vals = [self.tr("quality_keep"), self.tr("quality_95"), self.tr("quality_85"), self.tr("quality_75"), self.tr("quality_60")]
        self.q_cb = ttk.Combobox(row, textvariable=self.quality_val, width=12, state="readonly", values=q_vals)
        self.q_cb.pack(side="left", padx=4)
        row = ttk.Frame(box); row.pack(fill="x", pady=(4, 0))
        ttk.Label(row, text=self.tr("format_label")).pack(side="left")
        fmt_cb = ttk.Combobox(row, textvariable=self.out_format, width=12, state="readonly", values=[self.tr("format_keep"), "JPEG", "PNG", "WEBP"])
        fmt_cb.pack(side="left", padx=4)

        box = ttk.Labelframe(parent, text=self.tr("naming"), style="Card.TLabelframe"); box.pack(fill="x")
        ttk.Entry(box, textvariable=self.rename_rule).pack(fill="x")
        ttk.Label(box, text=self.tr("naming_hint"), style="Hint.TLabel", foreground="#4b5563", wraplength=420).pack(anchor="w", pady=(2, 0))
        self._update_out_widgets()

    def _insert_crop(self, prefix):
        if prefix == "center:": self.crop.set("center:800x800")
        elif prefix == "ratio:": self.crop.set("ratio:16:9")
        elif prefix == "box:": self.crop.set("box:100,50,900,650")
        elif prefix == "percent:": self.crop.set("percent:10,10,90,90")
        else: self.crop.set(prefix)
        self.crop_enabled.set(True)
        self.crop_entry.icursor("end"); self.crop_entry.focus()

    def _build_right(self, parent):
        right_paned = ttk.PanedWindow(parent, orient=tk.VERTICAL)
        right_paned.pack(fill="both", expand=True)

        top_bar = ttk.Frame(right_paned, padding=(0, 0, 0, 6)); right_paned.add(top_bar, weight=0)
        canvas_frame = ttk.Frame(right_paned); right_paned.add(canvas_frame, weight=1)

        bar1 = ttk.Frame(top_bar); bar1.pack(fill="x")
        ttk.Button(bar1, text="◀", width=3, command=lambda: self._step(-1)).pack(side="left")
        ttk.Button(bar1, text="▶", width=3, command=lambda: self._step(1)).pack(side="left", padx=2)
        ttk.Button(bar1, text=self.tr("refresh"), command=self._invalidate_preview).pack(side="left", padx=10)
        self.lbl_info = ttk.Label(bar1, text="", style="Hint.TLabel"); self.lbl_info.pack(side="left", padx=10)

        # 新增：预览显示处理后效果
        self.chk_show_result = ttk.Checkbutton(bar1, text=self.tr("show_result"), variable=self.show_result, command=self._invalidate_preview)
        self.chk_show_result.pack(side="left", padx=10)

        btn_del = ttk.Button(bar1, text=self.tr("btn_del_img"), command=self.delete_current_image)
        btn_del.pack(side="right", padx=10)

        bar2 = ttk.Frame(top_bar); bar2.pack(fill="x", pady=(4, 0))
        ttk.Label(bar2, text=self.tr("single_edit"), foreground="#2563eb").pack(side="left", padx=(0, 6))
        ttk.Button(bar2, text=self.tr("btn_rot_l"), width=6, command=lambda: self._single_edit("rotate", -90)).pack(side="left", padx=2)
        ttk.Button(bar2, text=self.tr("btn_rot_r"), width=6, command=lambda: self._single_edit("rotate", 90)).pack(side="left", padx=2)
        ttk.Button(bar2, text="↕ 180°", width=6, command=lambda: self._single_edit("rotate", 180)).pack(side="left", padx=2)
        ttk.Button(bar2, text=self.tr("btn_flip_h"), width=8, command=lambda: self._single_edit("flip", "h")).pack(side="left", padx=2)
        ttk.Button(bar2, text=self.tr("btn_flip_v"), width=8, command=lambda: self._single_edit("flip", "v")).pack(side="left", padx=2)
        ttk.Button(bar2, text=self.tr("btn_reset_img"), width=8, command=self._reset_single_edit).pack(side="left", padx=10)

        self.btn_toggle_global = ttk.Button(bar2, text=self.tr("btn_ignore_global"), command=self._toggle_ignore_global)
        self.btn_toggle_global.pack(side="left", padx=10)

        self.canvas = tk.Canvas(canvas_frame, bg="#1e1e1e" if self.is_dark_mode else "#f3f4f6", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", lambda e: self._invalidate_preview())

    def delete_current_image(self):
        if not self.files: return
        path = self.files[self.preview_idx]
        if messagebox.askyesno(self.tr("delete_confirm"), self.tr("delete_ask").format(name=path.name)):
            try:
                os.remove(path); self.files.pop(self.preview_idx)
                if self.preview_idx >= len(self.files): self.preview_idx = max(0, len(self.files) - 1)
                self._invalidate_preview()
                if hasattr(self, 'lbl_count'): self.lbl_count.configure(text=self.tr("found_n").format(n=len(self.files)) if self.files else self.tr("empty_dir"))
            except Exception as e: messagebox.showerror(self.tr("warn_title"), self.tr("delete_err").format(e=e))

    def _toggle_ignore_global(self):
        if not self.files: return
        path = str(self.files[self.preview_idx])
        if path in self.ignore_global_images:
            self.ignore_global_images.remove(path); self.btn_toggle_global.configure(text=self.tr("btn_ignore_global"))
        else:
            self.ignore_global_images.add(path); self.btn_toggle_global.configure(text=self.tr("btn_resume_global"))
        self._invalidate_preview()

    def _single_edit(self, action, val):
        if not self.files: return
        path = str(self.files[self.preview_idx])
        if path not in self.file_overrides: self.file_overrides[path] = {}
        p = self.file_overrides[path]
        if action == "rotate":
            curr = p.get("rotate", 0); p["rotate"] = (curr + val) % 360
        elif action == "flip":
            curr = p.get("flip", "")
            if val == "h": p["flip"] = "" if "h" in curr else ("hv" if "v" in curr else "h")
            elif val == "v": p["flip"] = "" if "v" in curr else ("hv" if "h" in curr else "v")
        self._invalidate_preview()

    def _reset_single_edit(self):
        if not self.files: return
        path = str(self.files[self.preview_idx])
        if path in self.file_overrides: del self.file_overrides[path]
        if path in self.manual_queue: del self.manual_queue[path]
        if path in self.ignore_global_images: self.ignore_global_images.remove(path)
        self._update_queue_label(); self._invalidate_preview()

    def _build_bottom(self, parent):
        bar = ttk.Frame(parent); bar.pack(fill="x", pady=(10, 0))
        self.progress = ttk.Progressbar(bar, mode="determinate")
        self.progress.pack(side="left", fill="x", expand=True, padx=(0, 10))
        ttk.Button(bar, text=self.tr("btn_open_folder"), command=self.open_current_folder).pack(side="left", padx=10)
        self.btn_go = ttk.Button(bar, text=self.tr("start"), style="Go.TButton", command=self.start)
        self.btn_go.pack(side="right")
        self.btn_cancel = ttk.Button(bar, text=self.tr("cancel_btn"), command=self.cancel_batch, state="disabled")
        self.btn_cancel.pack(side="right", padx=(0, 8))
        foot = ttk.Frame(parent); foot.pack(fill="x", pady=(4, 0))
        self.status = ttk.Label(foot, text=self.tr("ready"), style="Hint.TLabel"); self.status.pack(side="left")
        ttk.Label(foot, text=self.tr("copyright"), style="Hint.TLabel", foreground="#9ca3af").pack(side="right")

    def open_current_folder(self):
        if not self.files: return
        folder = self.files[0].parent
        if sys.platform == "win32": os.startfile(folder)
        elif sys.platform == "darwin": subprocess.Popen(["open", folder])
        else: subprocess.Popen(["xdg-open", folder])

    def _update_ai_state(self):
        try:
            # 仅用户主动勾选时懒加载；启动构建 UI 阶段不加载
            if getattr(self, "_ui_ready", False) and self.ai_enabled.get() and not HAS_YOLO_SAM:
                self._ensure_ai_loaded()
        except Exception:
            pass
        if hasattr(self, 'btn_manual_draw'):
            self.btn_manual_draw.configure(state="normal"); self.btn_manual_all.configure(state="normal")
            self.btn_manual_queue.configure(state="normal"); self.btn_manual_clear.configure(state="normal")
        self._invalidate_preview()

    def pick_folder(self):
        p = filedialog.askdirectory(title=self.tr("pick_folder_title"))
        if p:
            self.folder.set(p); self.preview_idx = 0
            self.manual_queue.clear(); self.global_scheme = None; self.file_overrides.clear()
            self.ignore_global_images.clear(); self._img_cache.clear(); self.file_sizes.clear()
            self._update_queue_label(); self._refresh_file_count()

    def pick_out_dir(self):
        p = filedialog.askdirectory(title=self.tr("pick_out_title"))
        if p: self.out_dir.set(p)

    def pick_backup_dir(self):
        p = filedialog.askdirectory(title=self.tr("pick_bak_title"))
        if p: self.backup_dir.set(p)

    def _update_out_widgets(self):
        if not hasattr(self, 'out_entry'): return
        is_new = self.out_mode.get() == "newdir"
        self.out_entry.configure(state="normal" if is_new else "disabled"); self.out_btn.configure(state="normal" if is_new else "disabled")
        is_bak = self.make_backup.get() and not is_new
        self.bak_entry.configure(state="normal" if is_bak else "disabled"); self.bak_btn.configure(state="normal" if is_bak else "disabled")

    def _validate_crop(self):
        spec = self.crop.get().strip()
        if not spec:
            if hasattr(self, 'lbl_crop_status'): self.lbl_crop_status.configure(text="")
            return
        try:
            if not self.files:
                if hasattr(self, 'lbl_crop_status'): self.lbl_crop_status.configure(text="✓ OK", style="Ok.TLabel")
                return
            img = self._load_for_preview(self.files[0])
            box = crop_box_from_spec(img, spec)
            if hasattr(self, 'lbl_crop_status'): self.lbl_crop_status.configure(text=f"✓ First img: {box[2]-box[0]}x{box[3]-box[1]}", style="Ok.TLabel")
        except Exception as e:
            if hasattr(self, 'lbl_crop_status'): self.lbl_crop_status.configure(text=f"✗ {e}", style="Warn.TLabel")

    def collect_files(self):
        f = self.folder.get().strip()
        if not f: return []
        root = Path(f).expanduser()
        if not root.is_dir(): return []
        it = root.rglob("*") if self.recursive.get() else root.glob("*")
        return sorted(p for p in it if p.is_file() and p.suffix.lower() in SUPPORTED_EXT)

    def _refresh_file_count(self):
        self.files = self.collect_files()
        txt = self.tr("found_n").format(n=len(self.files)) if self.files else self.tr("empty_dir")
        if hasattr(self, 'lbl_count'): self.lbl_count.configure(text=txt)
        if self.preview_idx >= len(self.files): self.preview_idx = 0
        self._validate_crop(); self._invalidate_preview()

    def _load_for_preview(self, path):
        key = str(path)
        if key in self._img_cache: return self._img_cache[key].copy()
        img = load_image(path)
        if img.width > 1600 or img.height > 1600: img.thumbnail((1600, 1600), _RESAMPLE["lanczos"])
        if len(self._img_cache) >= 8: self._img_cache.pop(next(iter(self._img_cache)))
        self._img_cache[key] = img.copy()
        return img

    def _current_params(self):
        try: rot = float(self.rotate.get() or 0)
        except ValueError: rot = 0.0
        q_val = (self.quality_val.get() or "keep").strip()
        q = None if "keep" in q_val.lower() else int(q_val.split()[0])
        fmt = self.out_format.get().strip()
        if any(x and x in fmt for x in (self.tr("format_keep"), "保持原格式", "Keep original", "Giữ định dạng gốc")):
            fmt = None
        out_size = self.final_size.get().strip()
        if any(x and x in out_size for x in (self.tr("original"), "原图", "Original", "Ảnh gốc")):
            out_size = ""

        return {
            "out_size": out_size, "rotate": rot, "flip": self.flip.get(), "fill": self.fill.get() or "white",
            "crop": self.crop.get().strip() if self.crop_enabled.get() else "", "scale": self.scale.get().strip() if self.scale_enabled.get() else "",
            "resample": self.resample_name.get(), "quality": q, "format": fmt,
            "auto_contrast": self.auto_contrast.get(), "auto_wb": self.auto_wb.get(),
            "brightness": self.brightness.get(), "contrast": self.contrast.get(), "saturation": self.saturation.get(),
            "ai_smart_crop": self.ai_enabled.get(), # 移除多余变量，直接绑定 ai_enabled
            "ai_engine": self.ai_engine.get(), "ai_crop_strategy": self.ai_crop_strategy.get(),
            "ai_enhance": self.ai_enabled.get() and self.ai_enhance.get(), "ai_show_box": self.show_box_global.get(),
            "ai_scale": self.ai_scale.get(), "ai_offset_x": self.ai_offset_x.get().strip(), "ai_offset_y": self.ai_offset_y.get().strip(),
            "ai_center_size": self.ai_center_size.get().strip(), "ai_fix_shape": self.ai_fix_shape.get(), "ai_box_shape": self.ai_box_shape.get().strip(),
            "border_width": self.border_size.get() if self.border_enabled.get() else 0, "border_color": self.border_color.get(),
            "radius": self.radius_size.get() if self.radius_enabled.get() else 0,
            "wm_enable": self.wm_enabled.get(), "wm_text": self.wm_text.get(), "wm_pos": self.wm_pos.get(),
            "wm_size": self.wm_size.get(), "wm_opacity": self.wm_opacity.get(), "_L": self.L
        }

    def _real_size_for(self, path):
        """读取真实像素尺寸（只读文件头并缓存）。预览缓存是缩略图，不能用来算裁剪。"""
        key = str(path)
        if key in self.file_sizes: return self.file_sizes[key]
        try:
            with Image.open(path) as im:
                size = im.size
            if size[0] > 0 and size[1] > 0:
                self.file_sizes[key] = size
                return size
        except Exception:
            pass
        return self._load_for_preview(path).size

    def _target_size_for(self, path):
        s = self.final_size.get().strip()
        origin_labels = (self.tr("original"), "原图", "Original", "Ảnh gốc")
        if s and not any(x and x in s for x in origin_labels):
            try:
                if re.fullmatch(r"\d+\s*[xX×,]\s*\d+", s):
                    return parse_size(s)
                if re.fullmatch(r"\d+(\.\d+)?%", s):
                    f = float(s.rstrip("%")) / 100.0
                    w, h = self._real_size_for(path)
                    return (max(1, int(w * f)), max(1, int(h * f)))
            except Exception:
                pass
        try: return self._real_size_for(path)
        except Exception: return (1000, 1000)

    def _invalidate_preview(self):
        if hasattr(self, 'canvas'):
            if self._preview_after: self.after_cancel(self._preview_after)
            self._preview_after = self.after(200, self._render)

    def _step(self, d):
        if not self.files: return
        self.preview_idx = (self.preview_idx + d) % len(self.files)
        self._invalidate_preview()

    def _render(self):
        self._preview_after = None
        if not hasattr(self, 'canvas'): return
        c = self.canvas; c.delete("all")
        W, H = max(c.winfo_width(), 1), max(c.winfo_height(), 1)
        if not self.files:
            c.create_text(W / 2, H / 2, text=self.tr("preview"), fill="#9ca3af", font=(self._font[0], 12))
            return
        path = self.files[self.preview_idx]

        is_ignored = str(path) in self.ignore_global_images
        if hasattr(self, 'btn_toggle_global'):
            self.btn_toggle_global.configure(text=self.tr("btn_resume_global") if is_ignored else self.tr("btn_ignore_global"))

        try:
            orig = self._load_for_preview(path)
            p = self._current_params()

            override_msg = ""
            if is_ignored:
                p.update({"rotate": 0, "flip": "", "crop": "", "scale": "", "auto_contrast": False, "ai_smart_crop": False, "ai_enhance": False, "out_size": "", "border_width": 0, "wm_enable": False})
                override_msg = " " + self.tr("tag_ignored")

            if str(path) in self.manual_queue:
                scheme = self.manual_queue[str(path)]
                p["crop"] = scheme.resolve_for(self._target_size_for(path))
                p["ai_smart_crop"] = False
                if scheme.force_size: p["out_size"] = scheme.force_size
                if is_ignored: override_msg += " " + self.tr("tag_manual")
            elif self.global_scheme and not is_ignored:
                scheme = self.global_scheme
                p["crop"] = scheme.resolve_for(self._target_size_for(path))
                p["ai_smart_crop"] = False
                if scheme.force_size: p["out_size"] = scheme.force_size

            if str(path) in self.file_overrides:
                ov = self.file_overrides[str(path)]
                for k, v in ov.items(): p[k] = v
                if not override_msg: override_msg = " " + self.tr("tag_adjust")

            c.create_text(W / 2, H / 2, text=self.tr("loading_ai"), fill="#6b7280", font=(self._font[0], 12))
            self.update_idletasks()

            tag = ""
            if self.show_result.get():
                res, crop_status, conf = transform(orig.copy(), p, show_box=False, idx=self.preview_idx + 1, orig_name=path.stem)
                if p.get("ai_smart_crop"): tag = f" [{p['ai_engine'].upper()}]"
                elif str(path) in self.manual_queue: tag = " " + self.tr("tag_manual")
                elif self.global_scheme: tag = " " + self.tr("tag_global")
            else:
                base = orig.copy()
                if p.get("rotate") or p.get("flip"):
                    base = transform(base, {"rotate": p.get("rotate", 0), "flip": p.get("flip", ""), "fill": p.get("fill", "white"), "resample": p.get("resample", "lanczos")})[0]

                if self.show_box_global.get() and (p.get("ai_smart_crop") or p.get("crop")):
                    p_show = dict(p)
                    for k in ("radius", "border_width", "auto_contrast", "auto_wb", "ai_enhance", "wm_enable", "scale"):
                        p_show[k] = 0 if k in ("radius", "border_width") else (False if k != "scale" else "")
                    p_show["brightness"] = 1.0; p_show["contrast"] = 1.0; p_show["saturation"] = 1.0
                    res, _, _ = transform(base, p_show, show_box=True, idx=self.preview_idx + 1, orig_name=path.stem)
                    tag = " " + self.tr("tag_box_only")
                else:
                    res = base; tag = " " + self.tr("tag_orig")

            c.delete("all")
            bw, bh = W - 20, H - 20
            if bw < 10 or bh < 10: return
            s = min(bw / res.width, bh / res.height, 1.0)
            disp = res.resize((max(1, int(res.width * s)), max(1, int(res.height * s))), _RESAMPLE["lanczos"])
            if disp.mode not in ("RGB", "L"):
                bg = Image.new("RGB", disp.size, (30, 30, 30) if self.is_dark_mode else (243, 244, 246))
                if disp.mode in ("RGBA", "LA"): bg.paste(disp, mask=disp.split()[-1])
                disp = bg
            self._preview_photo = ImageTk.PhotoImage(disp)
            c.create_image(W / 2, H / 2, image=self._preview_photo)
            self.lbl_info.configure(text=f"{self.preview_idx+1}/{len(self.files)}  {path.name}  → {res.width}x{res.height}{tag}{override_msg}")
        except Exception as e:
            c.create_text(W / 2, H / 2, text=f"Err: {e}", fill="#ef4444", width=W - 40)

    def open_manual_crop(self):
        if not self.files:
            messagebox.showinfo(self.tr("warn_title"), self.tr("no_files")); return
        path = self.files[self.preview_idx]
        img = self._load_for_preview(path)
        p = self._current_params()

        if str(path) not in self.ignore_global_images:
            if str(path) in self.file_overrides:
                for k, v in self.file_overrides[str(path)].items(): p[k] = v
            img = transform(img, {"rotate": p["rotate"], "flip": p["flip"], "fill": p["fill"], "resample": p["resample"]})[0]
        else:
            if str(path) in self.file_overrides:
                ov = self.file_overrides[str(path)]
                ovp = {"rotate": ov.get("rotate", 0), "flip": ov.get("flip", ""), "fill": p["fill"], "resample": p["resample"]}
                img = transform(img, ovp)[0]

        initial_box = None
        if str(path) in self.manual_queue: initial_box = self.manual_queue[str(path)].box

        dlg = CropDialog(self, img, f"Crop - {path.name}", self.L, self.size_presets, self.last_crop_state)
        if initial_box:
            dlg.box = list(initial_box); dlg._update_coords(); dlg._redraw()

        self.wait_window(dlg)
        if dlg.result:
            self.last_crop_state = {"aspect_ratio": dlg.aspect_ratio, "lock_ratio": dlg.lock_var.get(), "force_var": dlg.force_var.get(), "target_force_size": dlg.target_force_size, "quick_size": dlg.quick_size_var.get()}
            self._apply_crop_dialog_result(dlg.result, str(path), apply_all=False)

    def apply_manual_to_all(self):
        if not self.manual_queue:
            messagebox.showinfo(self.tr("warn_title"), self.tr("no_manual")); return
        self.global_scheme = list(self.manual_queue.values())[-1]
        self.manual_queue.clear(); self._update_queue_label(); self._invalidate_preview()
        messagebox.showinfo(self.tr("apply_all_ok"), self.tr("apply_all_msg"))

    def open_manual_queue(self):
        if not self.files: return
        for idx in range(self.preview_idx, len(self.files)):
            path = self.files[idx]
            img = self._load_for_preview(path)
            p = self._current_params()

            if str(path) not in self.ignore_global_images:
                if str(path) in self.file_overrides:
                    for k, v in self.file_overrides[str(path)].items(): p[k] = v
                img = transform(img, {"rotate": p["rotate"], "flip": p["flip"], "fill": p["fill"], "resample": p["resample"]})[0]
            else:
                if str(path) in self.file_overrides:
                    ov = self.file_overrides[str(path)]
                    ovp = {"rotate": ov.get("rotate", 0), "flip": ov.get("flip", ""), "fill": p["fill"], "resample": p["resample"]}
                    img = transform(img, ovp)[0]

            initial_box = None
            if str(path) in self.manual_queue: initial_box = self.manual_queue[str(path)].box

            dlg = CropDialog(self, img, f"[{idx+1}/{len(self.files)}] {path.name}", self.L, self.size_presets, self.last_crop_state)
            if initial_box:
                dlg.box = list(initial_box); dlg._update_coords(); dlg._redraw()

            self.wait_window(dlg)
            if dlg.result is None: break

            self.last_crop_state = {"aspect_ratio": dlg.aspect_ratio, "lock_ratio": dlg.lock_var.get(), "force_var": dlg.force_var.get(), "target_force_size": dlg.target_force_size, "quick_size": dlg.quick_size_var.get()}
            self._apply_crop_dialog_result(dlg.result, str(path), apply_all=False)
        self._invalidate_preview()

    def clear_manual_queue(self):
        self.manual_queue.clear(); self.global_scheme = None
        self._update_queue_label(); self._invalidate_preview()

    def _update_queue_label(self):
        if not hasattr(self, 'lbl_queue'): return
        n = len(self.manual_queue)
        parts = []
        if n: parts.append(self.tr("queue_manual").format(n=n))
        if self.global_scheme: parts.append(self.tr("queue_global"))
        self.lbl_queue.configure(text=self.tr("queue_prefix") + ", ".join(parts) if parts else self.tr("queue_empty"))

    def _refresh_preset_list(self):
        if hasattr(self, 'preset_cb'): self.preset_cb.configure(values=list(self.presets))

    def _snapshot(self) -> dict:
        p = self._current_params()
        if self.global_scheme: p["global_scheme"] = self.global_scheme.to_dict()
        return p

    def save_preset(self):
        name = simpledialog.askstring(self.tr("save_preset_title"), self.tr("save_preset_name"), parent=self)
        if not name: return
        self.presets[name] = self._snapshot(); self._save_presets(); self._refresh_preset_list(); self.preset_cb.set(name)
        messagebox.showinfo(self.tr("apply_all_ok"), self.tr("saved_preset").format(n=name))

    def load_preset(self):
        name = self.preset_cb.get()
        if not name or name not in self.presets: return
        p = self.presets[name]
        self.rotate.set(str(p.get("rotate", 0))); self.flip.set(p.get("flip", "") or "")
        self.fill.set(p.get("fill", "white") or "white"); self.crop.set(p.get("crop", "")); self.crop_enabled.set(bool(p.get("crop")))
        self.scale.set(p.get("scale", "")); self.scale_enabled.set(bool(p.get("scale"))); self.auto_contrast.set(p.get("auto_contrast", False))

        if "global_scheme" in p:
            try: self.global_scheme = CropScheme.from_dict(p["global_scheme"])
            except Exception: self.global_scheme = None
        else: self.global_scheme = None
        self._update_queue_label(); self._invalidate_preview()

    def delete_preset(self):
        name = self.preset_cb.get()
        if name and name in self.presets:
            if messagebox.askyesno(self.tr("preset_del"), self.tr("delete_preset_q").format(n=name)):
                del self.presets[name]; self._save_presets(); self._refresh_preset_list(); self.preset_cb.set("")

    def move_preset_up(self):
        name = self.preset_cb.get()
        if not name or name not in self.presets: return
        keys = list(self.presets.keys()); i = keys.index(name)
        if i <= 0: return
        keys[i - 1], keys[i] = keys[i], keys[i - 1]
        self.presets = {k: self.presets[k] for k in keys}
        self._save_presets(); self._refresh_preset_list(); self.preset_cb.set(name)

    def move_preset_down(self):
        name = self.preset_cb.get()
        if not name or name not in self.presets: return
        keys = list(self.presets.keys()); i = keys.index(name)
        if i >= len(keys) - 1: return
        keys[i], keys[i + 1] = keys[i + 1], keys[i]
        self.presets = {k: self.presets[k] for k in keys}
        self._save_presets(); self._refresh_preset_list(); self.preset_cb.set(name)

    def import_presets(self):
        p = filedialog.askopenfilename(filetypes=[("JSON", "*.json")])
        if not p: return
        try:
            data = json.loads(Path(p).read_text(encoding="utf-8"))
            if isinstance(data, dict):
                if "__version__" in data: data = data.get("presets", {})
                self.presets.update(data); self._save_presets(); self._refresh_preset_list()
                messagebox.showinfo(self.tr("apply_all_ok"), self.tr("imported_presets").format(n=len(data)))
        except Exception as e: messagebox.showerror(self.tr("warn_title"), str(e))

    def export_presets(self):
        p = filedialog.asksaveasfilename(defaultextension=".json", filetypes=[("JSON", "*.json")])
        if not p: return
        try:
            data = {"__version__": PRESET_VERSION, "presets": self.presets}
            Path(p).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
            messagebox.showinfo(self.tr("apply_all_ok"), self.tr("exported").format(p=p))
        except Exception as e: messagebox.showerror(self.tr("warn_title"), str(e))

    def start(self):
        if self._running: return
        params = self._current_params()
        if not self.files: return

        # AI 未加载却要用 AI：先加载，加载成功后自动继续
        if self.ai_enabled.get() and not HAS_YOLO_SAM:
            self._ensure_ai_loaded(pending=True)
            return
        
        # 方案冲突检测
        has_text_crop = self.crop_enabled.get() and self.crop.get().strip() != ""
        has_ai_crop = self.ai_enabled.get()
        has_manual_crop = len(self.manual_queue) > 0 or self.global_scheme is not None
        
        active_methods = sum([has_text_crop, has_ai_crop, has_manual_crop])
        if active_methods > 1:
            if not messagebox.askyesno(self.tr("conflict_title"), self.tr("conflict_msg")):
                return

        root = Path(self.folder.get()).expanduser()
        n = len(self.files)

        backup_root = out_root = None
        if self.out_mode.get() == "newdir":
            if not self.out_dir.get().strip():
                messagebox.showinfo(self.tr("warn_title"), self.tr("out_dir_empty")); return
            try:
                out_root = Path(self.out_dir.get()).expanduser()
                out_root.mkdir(parents=True, exist_ok=True)
            except Exception as e:
                messagebox.showerror(self.tr("warn_title"), f"{self.tr('out_dir_fail')}\n{e}"); return
            try:
                if out_root.resolve() == root.resolve():
                    messagebox.showwarning(self.tr("warn_title"), self.tr("out_same_as_src")); return
            except Exception:
                pass
        elif self.make_backup.get():
            if self.backup_dir.get().strip(): backup_root = Path(self.backup_dir.get()).expanduser()
            else:
                ts = datetime.now().strftime("%Y%m%d_%H%M%S")
                backup_root = root.parent / f"{root.name}_backup_{ts}"

        per_file_crop = {}
        for p in self.files:
            key = str(p)
            if key in self.manual_queue or self.global_scheme:
                try:
                    scheme = self.manual_queue[key] if key in self.manual_queue else self.global_scheme
                    size = self._target_size_for(p)
                    per_file_crop[key] = (scheme.resolve_for(size), scheme.force_size)
                except Exception: pass

        snapshot = {"ignore": set(self.ignore_global_images), "overrides": {k: dict(v) for k, v in self.file_overrides.items()}, "ai_review": bool(self.ai_review.get())}

        self._running = True; self.btn_go.configure(state="disabled")
        if hasattr(self, "btn_cancel"): self.btn_cancel.configure(state="normal")
        self._cancel_event.clear(); self._batch_started_at = time.time()
        self.progress.configure(maximum=n, value=0); self.status.configure(text=self.tr("processing"))

        t = threading.Thread(target=self._worker, args=(dict(params), root, backup_root, out_root, self.rename_rule.get().strip(), per_file_crop, max(1, int(self.workers.get())), snapshot), daemon=True)
        t.start()

    def cancel_batch(self):
        if not self._running: return
        if not messagebox.askyesno(self.tr("warn_title"), self.tr("cancel_ask")): return
        self._cancel_event.set()
        try: self.status.configure(text=self.tr("cancelled"))
        except Exception: pass

    def _worker(self, params, root, backup_root, out_root, rename_rule, per_file_crop, workers, snapshot):
        ok = fail = 0; cancelled = 0; errors = []; converted = []
        files = list(self.files); total = len(files)
        lock = threading.Lock(); done = 0; need_review = []
        ignore_set = snapshot["ignore"]; overrides_map = snapshot["overrides"]; ai_review_on = snapshot["ai_review"]
        cancel = self._cancel_event

        def do_one(p: Path):
            if cancel.is_set(): raise BatchCancelled()
            local = dict(params); local["ai_show_box"] = False
            is_ignored = str(p) in ignore_set
            if is_ignored: local.update({"rotate": 0, "flip": "", "crop": "", "scale": "", "auto_contrast": False, "ai_smart_crop": False, "ai_enhance": False, "out_size": "", "border_width": 0, "wm_enable": False})
            if str(p) in per_file_crop:
                spec, force_size = per_file_crop[str(p)]; local["crop"] = spec; local["ai_smart_crop"] = False
                if force_size: local["out_size"] = force_size
            if str(p) in overrides_map:
                for k, v in overrides_map[str(p)].items(): local[k] = v

            src = Image.open(p)
            try:
                src.load(); orig_fmt = src.format
                icc = src.info.get("icc_profile"); dpi = src.info.get("dpi")
                qtables = getattr(src, "quantization", None)
                img = ImageOps.exif_transpose(src)
            finally: src.close()

            exif = img.info.get("exif"); idx = files.index(p) + 1
            img_out, crop_status, conf = transform(img, local, idx=idx, orig_name=p.stem)

            if local.get("ai_smart_crop") and ai_review_on:
                if crop_status == "center_fallback" or conf < 0.5:
                    with lock: need_review.append(p)

            rel = p.relative_to(root)
            to_fmt = local.get("format")
            suffix = suffix_for_format(to_fmt, rel.suffix) if to_fmt else rel.suffix
            stem = rel.stem
            if out_root:
                if rename_rule:
                    pad = max(2, len(str(total)))
                    stem = (rename_rule.replace("{index}", f"{idx:0{pad}d}")
                            .replace("{name}", rel.stem).replace("{stem}", rel.stem)
                            .replace("{date}", datetime.now().strftime("%Y%m%d"))
                            .replace("{time}", datetime.now().strftime("%H%M%S")))
                dst = out_root / rel.parent / (stem + suffix)
            else:
                if to_fmt and suffix.lower() != p.suffix.lower():
                    dst = p.with_suffix(suffix)
                    if dst.exists():
                        dst = p.with_name(f"{p.stem}_converted{suffix}")
                        k = 2
                        while dst.exists():
                            dst = p.with_name(f"{p.stem}_converted{k}{suffix}"); k += 1
                    with lock: converted.append(f"{p.name} -> {dst.name}")
                else:
                    dst = p
                if backup_root is not None:
                    bak = backup_root / rel; bak.parent.mkdir(parents=True, exist_ok=True)
                    if not bak.exists(): shutil.copy2(p, bak)
            save_image(img_out, dst, orig_fmt, exif, icc, dpi, qtables, quality=local.get("quality"), to_format=to_fmt)

        pool = ThreadPoolExecutor(max_workers=workers)
        try:
            futures = {pool.submit(do_one, p): p for p in files}
            for fut in as_completed(futures):
                p = futures[fut]
                with lock:
                    done += 1
                    try:
                        fut.result(); ok += 1
                    except BatchCancelled:
                        cancelled += 1
                    except Exception as e:
                        fail += 1; errors.append(f"{p.name}: {e}")
                    n_done = done
                if n_done == total or n_done % 5 == 0 or n_done <= 3:
                    self._ui_queue.put(("progress", n_done, total, p.name))
                if cancel.is_set():
                    pool.shutdown(wait=False, cancel_futures=True)
                    break
        finally:
            pool.shutdown(wait=True)

        skipped = max(0, total - ok - fail - cancelled)
        log_path = None
        if errors:
            try:
                log_dir = out_root or backup_root or root
                log_path = Path(log_dir) / f"failed_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
                log_path.parent.mkdir(parents=True, exist_ok=True)
                log_path.write_text("\n".join(errors), encoding="utf-8")
            except Exception:
                log_path = None
        self._ui_queue.put(("done", ok, fail, errors, backup_root, out_root, need_review,
                            cancel.is_set(), list(converted), skipped, log_path))


    def _poll_ui_queue(self):
        """所有后台线程只往队列发消息，Tk 只在主线程被触碰。"""
        while True:
            try:
                msg = self._ui_queue.get_nowait()
            except queue.Empty:
                break
            try:
                kind = msg[0]
                if kind == "progress":
                    self._on_progress(*msg[1:])
                elif kind == "done":
                    self._on_done(*msg[1:])
                elif kind == "status":
                    self.status.configure(text=msg[1])
                elif kind == "error":
                    messagebox.showerror(msg[1], msg[2])
                elif kind == "ai_init":
                    _, ok, info, pick_y, pick_s = msg
                    if pick_y: self.yolo_model_name.set(pick_y)
                    if pick_s: self.sam_model_name.set(pick_s)
                    if ok:
                        self.status.configure(text=self.tr("ai_ready"))
                        if self._pending_start:
                            self._pending_start = False
                            self.after(200, self.start)
                    else:
                        was_pending = self._pending_start
                        self._pending_start = False
                        self.status.configure(text=self.tr("ai_not_ready").format(m=info))
                        if was_pending:
                            messagebox.showwarning(self.tr("warn_title"),
                                                   f"{self.tr('ai_not_ready').format(m=info)}\n\n本次处理已取消。")
                elif kind == "ai_reload":
                    _, ok, info, real_y, real_s = msg
                    if ok:
                        self.status.configure(text=f"AI 引擎加载成功 ({real_y} + {real_s})")
                    else:
                        messagebox.showerror(self.tr("warn_title"), info)
                        self.status.configure(text=self.tr("ai_not_ready").format(m=info))
            except tk.TclError:
                continue          # 界面正在重建，下一条消息再试
            except Exception:
                traceback.print_exc()
        try:
            self.after(120, self._poll_ui_queue)
        except tk.TclError:
            pass

    def _on_progress(self, i, total, name):
        self.progress.configure(value=i)
        pct = int(i * 100 / total) if total else 0
        eta = ""
        if i >= 2 and self._batch_started_at:
            elapsed = time.time() - self._batch_started_at
            left = max(0, int(elapsed / i * (total - i)))
            eta = " · " + self.tr("eta").format(s=f"{left // 60}:{left % 60:02d}")
        self.status.configure(text=f"({i}/{total}) {pct}%{eta}  {name}")

    def _on_done(self, ok, fail, errors, backup_root, out_root, need_review,
                 was_cancelled=False, converted=None, skipped=0, log_path=None):
        self._running = False
        self._cancel_event.clear()
        if hasattr(self, "btn_go"): self.btn_go.configure(state="normal")
        if hasattr(self, "btn_cancel"): self.btn_cancel.configure(state="disabled")
        converted = converted or []
        self._last_out_dir = out_root or backup_root

        if was_cancelled:
            msg = self.tr("result_cancel").format(ok=ok, fail=fail, skip=skipped)
            self.status.configure(text=self.tr("cancelled"))
        else:
            msg = self.tr("result_ok_fail").format(ok=ok, fail=fail)
            self.status.configure(text=self.tr("result_ok_fail").format(ok=ok, fail=fail))
        if out_root: msg += "\n" + self.tr("result_out").format(p=out_root)
        elif backup_root: msg += "\n" + self.tr("result_bak").format(p=backup_root)
        if converted:
            msg += "\n" + self.tr("fmt_conv_note") + "\n" + "\n".join(converted[:5])
            if len(converted) > 5: msg += f"\n… (+{len(converted) - 5})"
        if errors:
            msg += self.tr("result_errors") + "\n".join(errors[:10])
            if len(errors) > 10: msg += f"\n… (+{len(errors) - 10})"
            if log_path: msg += "\n" + str(log_path)
        title = self.tr("cancelled") if was_cancelled else self.tr("result_title")
        (messagebox.showwarning if (fail and not was_cancelled) else messagebox.showinfo)(title, msg)

        if need_review and self.files and not was_cancelled:
            ans = messagebox.askyesno(self.tr("review_remind"), self.tr("ai_review_q").format(n=len(need_review)))
            if ans: self._start_review(need_review)

        if self.clear_manual_after_run.get():
            self.manual_queue.clear()
            self._update_queue_label()

        self._img_cache.clear(); self.file_sizes.clear(); self._refresh_file_count()

    def _start_review(self, review_files):
        saved_any = False
        for p in review_files:
            try: self.preview_idx = self.files.index(p); self._invalidate_preview()
            except ValueError: pass
            img = self._load_for_preview(p)
            dlg = CropDialog(self, img, f"[Review] {p.name}", self.L, self.size_presets, self.last_crop_state)
            self.wait_window(dlg)
            if dlg.result is None: break
            self.last_crop_state = {"aspect_ratio": dlg.aspect_ratio, "lock_ratio": dlg.lock_var.get(), "force_var": dlg.force_var.get(), "target_force_size": dlg.target_force_size, "quick_size": dlg.quick_size_var.get()}
            self._apply_crop_dialog_result(dlg.result, str(p), apply_all=False)
            saved_any = True
        self._invalidate_preview()
        if saved_any: messagebox.showinfo(self.tr("review_done"), self.tr("review_done_msg"))

if __name__ == "__main__":
    try:
        App().mainloop()
    except Exception:
        traceback.print_exc()
        input("Press Enter to exit...")