"""Tkinter GUI for tuning Gogo EDU emotion micro-motions.

The tool edits a JSON choreography made of small steps such as pose, joint,
ear, expression, audio, and delay. It is intentionally simple and local so it
can be launched from Cursor or PowerShell without a web server.
"""

from __future__ import annotations

import copy
import json
import random
import sys
import threading
import time
import traceback
from pathlib import Path
from tkinter import (
    BOTH,
    END,
    LEFT,
    RIGHT,
    VERTICAL,
    Button,
    Checkbutton,
    Entry,
    Frame,
    Label,
    LabelFrame,
    Listbox,
    Menu,
    PanedWindow,
    StringVar,
    Text,
    Tk,
    Toplevel,
    BooleanVar,
    filedialog,
    messagebox,
    ttk,
)
from typing import Any

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from aidog_sdk import AiDog, EarAction, ExpressionAction, Tone


DEFAULT_ADDRESS = "2A:94:34:C7:EB:B0"
TEMPLATE_DIR = _REPO_ROOT / "aidog_sdk" / "tools" / "motion_templates"

POSE_NAMES = ["cog_x", "cog_z", "roll", "pitch"]
FOOT_NAMES = [
    "foot_0_x",
    "foot_0_z",
    "foot_1_x",
    "foot_1_z",
    "foot_2_x",
    "foot_2_z",
    "foot_3_x",
    "foot_3_z",
]
JOINT_NAMES = [
    "joint_0_1",
    "joint_0_2",
    "joint_1_1",
    "joint_1_2",
    "joint_2_1",
    "joint_2_2",
    "joint_3_1",
    "joint_3_2",
]


def _item(name: str, lo: float, hi: float) -> dict[str, Any]:
    return {"name": name, "min": lo, "max": hi}


CURVE_NAMES = ["linear", "ease_out", "ease_in", "bounce", "settle"]


def _surprised_recoil_steps(level: str) -> list[dict[str, Any]]:
    settings = {
        "natural": {
            "recoil_x": (-8, -13),
            "recoil_z": (100, 96),
            "recoil_pitch": (-4, -7),
            "recoil_ms": 300,
            "brace": 0.35,
            "brace_delta": (-3, -5),
            "hold_ms": 170,
            "recover_ms": 420,
            "audio": 0.0,
        },
        "more_alive": {
            "recoil_x": (-14, -20),
            "recoil_z": (96, 90),
            "recoil_pitch": (-7, -11),
            "recoil_ms": 340,
            "brace": 0.55,
            "brace_delta": (-5, -8),
            "hold_ms": 210,
            "recover_ms": 460,
            "audio": 0.18,
        },
        "too_much": {
            "recoil_x": (-20, -27),
            "recoil_z": (92, 86),
            "recoil_pitch": (-10, -15),
            "recoil_ms": 380,
            "brace": 0.8,
            "brace_delta": (-7, -11),
            "hold_ms": 260,
            "recover_ms": 520,
            "audio": 0.35,
        },
    }[level]
    brace_lo, brace_hi = settings["brace_delta"]
    recoil_x_lo, recoil_x_hi = settings["recoil_x"]
    recoil_z_lo, recoil_z_hi = settings["recoil_z"]
    recoil_pitch_lo, recoil_pitch_hi = settings["recoil_pitch"]
    return [
        {"type": "basic_mode", "label": "进入 BASIC", "delay_ms": 220},
        {
            "type": "default_pose",
            "label": "基础姿态",
            "roll": 0,
            "pitch": 0,
            "x": 5,
            "z": 110,
            "delay_ms": 220,
        },
        {
            "type": "expression",
            "label": "惊讶眼神",
            "choices": ["SCARED_01", "SCARED_02", "ALERT", "DOUBT_03"],
            "delay_ms": 35,
        },
        {
            "type": "ear",
            "label": "耳朵突然竖起",
            "choices": ["EAR_STAND", "EAR_FLICK_LEFT_AND_RIGHT_UP", "EAR_FLICK_EXCITED"],
            "delay_ms": 45,
        },
        {
            "type": "audio",
            "label": "可选惊讶音效",
            "probability": settings["audio"],
            "choices": ["UH", "ALERT", "DOUBT"],
            "delay_ms": 0,
        },
        {
            "type": "joint",
            "label": "可选前腿惊吓绷紧",
            "probability": settings["brace"],
            "duration_ms": 140,
            "curve": "ease_out",
            "items": [_item("joint_0_2", brace_lo, brace_hi), _item("joint_2_2", brace_lo, brace_hi)],
            "delay_ms": 20,
        },
        {
            "type": "pose",
            "label": "快速后缩下沉",
            "duration_ms": settings["recoil_ms"],
            "curve": "ease_out",
            "items": [
                _item("cog_x", recoil_x_lo, recoil_x_hi),
                _item("cog_z", recoil_z_lo, recoil_z_hi),
                _item("pitch", recoil_pitch_lo, recoil_pitch_hi),
            ],
            "delay_ms": settings["hold_ms"],
        },
        {
            "type": "ear",
            "label": "可选单耳惊跳",
            "probability": 0.45 if level == "natural" else 0.7,
            "choices": ["EAR_FLICK_LEFT_QUICK", "EAR_FLICK_RIGHT_QUICK", "EAR_FLICK_ALTERNATE"],
            "delay_ms": 80,
        },
        {
            "type": "pose",
            "label": "小回弹",
            "duration_ms": 190 if level == "natural" else 230,
            "curve": "bounce",
            "items": [
                _item("cog_x", 0, 3),
                _item("cog_z", 104, 108),
                _item("pitch", -2, 1),
            ],
            "delay_ms": 80,
        },
        {
            "type": "joint",
            "label": "可选前腿放松",
            "probability": settings["brace"],
            "duration_ms": 170,
            "curve": "settle",
            "items": [_item("joint_0_2", -brace_lo, -brace_hi), _item("joint_2_2", -brace_lo, -brace_hi)],
            "delay_ms": 40,
        },
        {
            "type": "pose",
            "label": "慢回正",
            "duration_ms": settings["recover_ms"],
            "curve": "settle",
            "items": [_item("cog_x", 5, 5), _item("pitch", 0, 0), _item("roll", 0, 0), _item("cog_z", 110, 110)],
            "delay_ms": 80,
        },
        {
            "type": "ear_percentage",
            "label": "耳朵落回警觉位",
            "min": 62,
            "max": 76,
            "delay_ms": 110,
        },
        {"type": "ear", "label": "耳朵二档", "choices": ["EAR_PEAR2"], "delay_ms": 0},
    ]


SURPRISED_RECOIL_TEMPLATES: dict[str, dict[str, Any]] = {
    name: {"name": f"SURPRISED_RECOIL {name}", "seed": "", "steps": _surprised_recoil_steps(name)}
    for name in ("natural", "more_alive", "too_much")
}


class MotionChoreographerApp:
    def __init__(self, root: Tk):
        self.root = root
        self.root.title("Gogo EDU 动作编排器")
        self.root.geometry("1200x760")

        self.template = copy.deepcopy(SURPRISED_RECOIL_TEMPLATES["natural"])
        self.selected_index: int | None = None
        self.dog: AiDog | None = None
        self.current_file_path: Path | None = None
        self.pose_state = {"cog_x": 5.0, "cog_z": 110.0, "roll": 0.0, "pitch": 0.0}
        self.running = False
        self._build_ui()
        self._load_template_into_ui()

    def _build_ui(self) -> None:
        self.root.option_add("*Font", "{Microsoft YaHei} 10")
        self._build_menu()

        main = PanedWindow(self.root, orient="horizontal", sashwidth=6)
        main.pack(fill=BOTH, expand=True)

        left = Frame(main, padx=8, pady=8)
        center = Frame(main, padx=8, pady=8)
        right = Frame(main, padx=8, pady=8)
        main.add(left, minsize=300)
        main.add(center, minsize=470)
        main.add(right, minsize=330)

        Label(left, text="步骤时间线").pack(anchor="w")
        self.step_list = Listbox(left, height=28)
        self.step_list.pack(fill=BOTH, expand=True)
        self.step_list.bind("<<ListboxSelect>>", lambda _e: self._on_step_select())

        step_buttons = Frame(left)
        step_buttons.pack(fill="x", pady=(8, 0))
        Button(step_buttons, text="新增", command=self._add_step).pack(side=LEFT)
        Button(step_buttons, text="复制", command=self._copy_step).pack(side=LEFT, padx=4)
        Button(step_buttons, text="删除", command=self._delete_step).pack(side=LEFT)
        Button(step_buttons, text="上移", command=lambda: self._move_step(-1)).pack(side=LEFT, padx=4)
        Button(step_buttons, text="下移", command=lambda: self._move_step(1)).pack(side=LEFT)

        self.editor_frame = LabelFrame(center, text="步骤编辑")
        self.editor_frame.pack(fill=BOTH, expand=True)
        self.editor_vars: dict[str, Any] = {}
        self.items_tree: ttk.Treeview | None = None
        self.choices_list: Listbox | None = None

        log_frame = LabelFrame(center, text="日志")
        log_frame.pack(fill=BOTH, expand=True, pady=(8, 0))
        self.log_text = Text(log_frame, height=10)
        self.log_text.pack(fill=BOTH, expand=True)

        self._build_right_panel(right)

    def _build_menu(self) -> None:
        menu = Menu(self.root)
        file_menu = Menu(menu, tearoff=0)
        file_menu.add_command(label="加载 JSON", command=self._load_json)
        file_menu.add_command(label="保存 JSON", command=self._save_json)
        file_menu.add_command(label="另存为 JSON", command=self._save_json_as)
        file_menu.add_separator()
        file_menu.add_command(label="退出", command=self.root.destroy)
        menu.add_cascade(label="文件", menu=file_menu)
        self.root.config(menu=menu)

    def _build_right_panel(self, parent: Frame) -> None:
        conn = LabelFrame(parent, text="连接")
        conn.pack(fill="x")
        Label(conn, text="地址").grid(row=0, column=0, sticky="w")
        self.address_var = StringVar(value=DEFAULT_ADDRESS)
        Entry(conn, textvariable=self.address_var, width=28).grid(row=0, column=1, sticky="ew", padx=4)
        Label(conn, text="前缀").grid(row=1, column=0, sticky="w")
        self.prefix_var = StringVar(value="Gogobot")
        Entry(conn, textvariable=self.prefix_var, width=28).grid(row=1, column=1, sticky="ew", padx=4)
        Button(conn, text="扫描", command=self._scan).grid(row=2, column=0, sticky="ew", pady=4)
        Button(conn, text="连接", command=self._connect).grid(row=2, column=1, sticky="ew", pady=4)
        Button(conn, text="断开", command=self._disconnect).grid(row=3, column=0, sticky="ew")
        Button(conn, text="复位", command=self._reset_robot).grid(row=3, column=1, sticky="ew")
        conn.columnconfigure(1, weight=1)

        safety = LabelFrame(parent, text="安全")
        safety.pack(fill="x", pady=(8, 0))
        self.disable_tof_var = BooleanVar(value=True)
        Checkbutton(safety, text="运行前禁用 TOF", variable=self.disable_tof_var).pack(anchor="w")

        files = LabelFrame(parent, text="动作文件")
        files.pack(fill="x", pady=(8, 0))
        self.file_path_var = StringVar(value="未保存")
        Label(files, textvariable=self.file_path_var, anchor="w", wraplength=280, justify=LEFT).pack(fill="x", padx=4, pady=(2, 4))
        file_buttons = Frame(files)
        file_buttons.pack(fill="x")
        Button(file_buttons, text="加载 JSON", command=self._load_json).pack(side=LEFT, expand=True, fill="x")
        Button(file_buttons, text="保存", command=self._save_json).pack(side=LEFT, expand=True, fill="x", padx=4)
        Button(file_buttons, text="另存为", command=self._save_json_as).pack(side=LEFT, expand=True, fill="x")
        action_buttons = Frame(files)
        action_buttons.pack(fill="x", pady=(4, 0))
        Button(action_buttons, text="新建动作", command=self._new_action).pack(side=LEFT, expand=True, fill="x")
        Button(action_buttons, text="清空时间线", command=self._clear_timeline).pack(side=LEFT, expand=True, fill="x", padx=(4, 0))

        template = LabelFrame(parent, text="模板")
        template.pack(fill="x", pady=(8, 0))
        Button(template, text="natural", command=lambda: self._set_template("natural")).pack(side=LEFT)
        Button(template, text="more_alive", command=lambda: self._set_template("more_alive")).pack(side=LEFT, padx=4)
        Button(template, text="too_much", command=lambda: self._set_template("too_much")).pack(side=LEFT)

        run = LabelFrame(parent, text="运行")
        run.pack(fill="x", pady=(8, 0))
        Label(run, text="Seed").grid(row=0, column=0, sticky="w")
        self.seed_var = StringVar(value="")
        Entry(run, textvariable=self.seed_var, width=16).grid(row=0, column=1, sticky="ew", padx=4)
        Button(run, text="运行当前步骤", command=self._run_selected_step).grid(row=1, column=0, sticky="ew", pady=4)
        Button(run, text="从当前运行", command=self._run_from_selected).grid(row=1, column=1, sticky="ew", pady=4)
        Button(run, text="运行完整动作", command=self._run_all).grid(row=2, column=0, columnspan=2, sticky="ew")
        Button(run, text="干跑打印参数", command=self._dry_run_all).grid(row=3, column=0, columnspan=2, sticky="ew", pady=(4, 0))
        run.columnconfigure(1, weight=1)

        help_box = LabelFrame(parent, text="步骤类型")
        help_box.pack(fill=BOTH, expand=True, pady=(8, 0))
        Label(
            help_box,
            justify=LEFT,
            text=(
                "pose: cog_x/cog_z/roll/pitch 绝对目标\n"
                "joint/foot: 关节/足端相对增量\n"
                "ear: 耳朵动作枚举\n"
                "ear_percentage: 耳位百分比\n"
                "expression/audio: 表情/音效\n"
                "delay/basic_mode/default_pose: 辅助步骤\n\n"
                "min/max 为随机范围；相同值表示固定值。\n"
                "curve 用于 pose/joint/foot 的平滑变速。"
            ),
        ).pack(anchor="nw")

    def _log(self, message: str) -> None:
        self.log_text.insert(END, message + "\n")
        self.log_text.see(END)
        self.root.update_idletasks()

    def _set_template(self, name: str) -> None:
        self.template = copy.deepcopy(SURPRISED_RECOIL_TEMPLATES[name])
        self.current_file_path = None
        self._update_file_path_label(f"内置模板: {self.template.get('name', name)}")
        self._load_template_into_ui()
        self._log(f"[template] loaded {name}")

    def _starter_steps(self) -> list[dict[str, Any]]:
        return [
            {"type": "basic_mode", "label": "进入 BASIC", "delay_ms": 220},
            {
                "type": "default_pose",
                "label": "基础姿态",
                "roll": 0,
                "pitch": 0,
                "x": 5,
                "z": 110,
                "delay_ms": 220,
            },
        ]

    def _new_action(self) -> None:
        if not messagebox.askyesno("新建动作", "新建动作会关闭当前时间线，未保存内容不会自动保留。继续吗？"):
            return
        self.template = {"name": "NEW_ACTION", "seed": "", "steps": self._starter_steps()}
        self.current_file_path = None
        self._update_file_path_label("未保存")
        self._load_template_into_ui()
        self._log("[file] new action")

    def _clear_timeline(self) -> None:
        if not messagebox.askyesno("清空时间线", "将删除第 3 步之后的内容，并保留进入 BASIC 和基础姿态。继续吗？"):
            return
        self._apply_editor()
        self.template["steps"] = self._preserved_starter_steps()
        self.selected_index = 0
        self._load_template_into_ui()
        self._log("[edit] timeline cleared, starter steps preserved")

    def _preserved_starter_steps(self) -> list[dict[str, Any]]:
        steps = self.template.get("steps", [])
        if len(steps) >= 2 and steps[0].get("type") == "basic_mode" and steps[1].get("type") == "default_pose":
            return copy.deepcopy(steps[:2])
        return self._starter_steps()

    def _load_template_into_ui(self) -> None:
        self.seed_var.set(str(self.template.get("seed", "")) if hasattr(self, "seed_var") else "")
        self._refresh_step_list()
        if self.template["steps"]:
            self.step_list.selection_set(0)
            self._on_step_select()

    def _refresh_step_list(self) -> None:
        self.step_list.delete(0, END)
        for idx, step in enumerate(self.template["steps"], start=1):
            probability = float(step.get("probability", 1.0))
            prob = "" if probability >= 1.0 else f" p={probability:.2g}"
            self.step_list.insert(END, f"{idx:02d}. {step.get('type', '')} - {step.get('label', '')}{prob}")

    def _current_step(self) -> dict[str, Any] | None:
        if self.selected_index is None:
            return None
        if not (0 <= self.selected_index < len(self.template["steps"])):
            return None
        return self.template["steps"][self.selected_index]

    def _on_step_select(self) -> None:
        selection = self.step_list.curselection()
        if not selection:
            return
        self.selected_index = int(selection[0])
        self._render_step_editor()

    def _clear_editor(self) -> None:
        for child in self.editor_frame.winfo_children():
            child.destroy()
        self.editor_vars = {}
        self.items_tree = None
        self.choices_list = None

    def _render_step_editor(self) -> None:
        self._clear_editor()
        step = self._current_step()
        if step is None:
            return

        fields = Frame(self.editor_frame)
        fields.pack(fill="x", padx=8, pady=8)

        self._add_field(fields, "label", "标签", step.get("label", ""), 0)
        self._add_combo(fields, "type", "类型", step.get("type", "delay"), 1, [
            "pose",
            "joint",
            "foot",
            "ear",
            "ear_percentage",
            "expression",
            "audio",
            "delay",
            "basic_mode",
            "default_pose",
        ])
        self._add_field(fields, "probability", "概率", step.get("probability", 1.0), 2)
        self._add_field(fields, "duration_ms", "执行时间", step.get("duration_ms", ""), 3)
        self._add_field(fields, "delay_ms", "后延时", step.get("delay_ms", 0), 4)

        step_type = step.get("type")
        if step_type in ("pose", "joint", "foot"):
            self._add_combo(fields, "curve", "曲线", step.get("curve", "linear"), 5, CURVE_NAMES)
            self._render_items_editor(step)
        elif step_type in ("ear", "expression", "audio"):
            self._render_choices_editor(step)
        elif step_type == "ear_percentage":
            self._render_range_editor(step, "min", "max")
        elif step_type == "default_pose":
            self._render_default_pose_editor(step)

        Button(self.editor_frame, text="应用修改", command=self._apply_editor).pack(anchor="e", padx=8, pady=8)

    def _add_field(self, parent: Frame, key: str, label: str, value: Any, row: int) -> None:
        Label(parent, text=label).grid(row=row, column=0, sticky="w", pady=2)
        var = StringVar(value=str(value))
        Entry(parent, textvariable=var, width=32).grid(row=row, column=1, sticky="ew", pady=2)
        self.editor_vars[key] = var
        parent.columnconfigure(1, weight=1)

    def _add_combo(self, parent: Frame, key: str, label: str, value: str, row: int, values: list[str]) -> None:
        Label(parent, text=label).grid(row=row, column=0, sticky="w", pady=2)
        var = StringVar(value=value)
        combo = ttk.Combobox(parent, textvariable=var, values=values, state="readonly", width=30)
        combo.grid(row=row, column=1, sticky="ew", pady=2)
        self.editor_vars[key] = var

    def _render_range_editor(self, step: dict[str, Any], min_key: str, max_key: str) -> None:
        box = LabelFrame(self.editor_frame, text="随机范围")
        box.pack(fill="x", padx=8, pady=4)
        self._add_field(box, min_key, "min", step.get(min_key, 0), 0)
        self._add_field(box, max_key, "max", step.get(max_key, 0), 1)

    def _render_default_pose_editor(self, step: dict[str, Any]) -> None:
        box = LabelFrame(self.editor_frame, text="基础姿态")
        box.pack(fill="x", padx=8, pady=4)
        for row, key in enumerate(["roll", "pitch", "x", "z"]):
            self._add_field(box, key, key, step.get(key, 0), row)

    def _render_items_editor(self, step: dict[str, Any]) -> None:
        box = LabelFrame(self.editor_frame, text="参数项")
        box.pack(fill=BOTH, expand=True, padx=8, pady=4)
        tree = ttk.Treeview(box, columns=("name", "min", "max"), show="headings", height=8)
        for col in ("name", "min", "max"):
            tree.heading(col, text=col)
            tree.column(col, width=110)
        tree.pack(side=LEFT, fill=BOTH, expand=True)
        scrollbar = ttk.Scrollbar(box, orient=VERTICAL, command=tree.yview)
        scrollbar.pack(side=RIGHT, fill="y")
        tree.configure(yscrollcommand=scrollbar.set)
        for item in step.get("items", []):
            tree.insert("", END, values=(item.get("name", ""), item.get("min", 0), item.get("max", 0)))
        self.items_tree = tree

        buttons = Frame(self.editor_frame)
        buttons.pack(fill="x", padx=8)
        Button(buttons, text="新增参数", command=self._add_item_dialog).pack(side=LEFT)
        Button(buttons, text="编辑参数", command=self._edit_item_dialog).pack(side=LEFT, padx=4)
        Button(buttons, text="删除参数", command=self._delete_item).pack(side=LEFT)

    def _render_choices_editor(self, step: dict[str, Any]) -> None:
        box = LabelFrame(self.editor_frame, text="候选枚举")
        box.pack(fill=BOTH, expand=True, padx=8, pady=4)
        choices = Listbox(box, height=8)
        choices.pack(fill=BOTH, expand=True)
        for choice in step.get("choices", []):
            choices.insert(END, choice)
        self.choices_list = choices

        buttons = Frame(self.editor_frame)
        buttons.pack(fill="x", padx=8)
        Button(buttons, text="新增候选", command=self._add_choice_dialog).pack(side=LEFT)
        Button(buttons, text="删除候选", command=self._delete_choice).pack(side=LEFT, padx=4)

    def _apply_editor(self) -> None:
        step = self._current_step()
        if step is None:
            return
        step["label"] = self.editor_vars["label"].get()
        step["type"] = self.editor_vars["type"].get()
        step["probability"] = self._parse_float(self.editor_vars["probability"].get(), 1.0)
        step["delay_ms"] = self._parse_int(self.editor_vars["delay_ms"].get(), 0)
        duration = self.editor_vars["duration_ms"].get().strip()
        if duration:
            step["duration_ms"] = self._parse_int(duration, 0)
        elif "duration_ms" in step:
            del step["duration_ms"]
        if "curve" in self.editor_vars:
            step["curve"] = self.editor_vars["curve"].get()
        elif "curve" in step:
            del step["curve"]

        for key in ["min", "max", "roll", "pitch", "x", "z"]:
            if key in self.editor_vars:
                step[key] = self._parse_float(self.editor_vars[key].get(), 0.0)

        if self.items_tree is not None:
            step["items"] = []
            for row_id in self.items_tree.get_children():
                name, lo, hi = self.items_tree.item(row_id, "values")
                step["items"].append({"name": name, "min": self._parse_float(lo, 0.0), "max": self._parse_float(hi, 0.0)})

        if self.choices_list is not None:
            step["choices"] = [self.choices_list.get(i) for i in range(self.choices_list.size())]

        self._refresh_step_list()
        if self.selected_index is not None:
            self.step_list.selection_set(self.selected_index)
        self._log("[edit] step updated")

    def _parse_float(self, value: Any, default: float) -> float:
        try:
            return float(value)
        except (TypeError, ValueError):
            return default

    def _parse_int(self, value: Any, default: int) -> int:
        try:
            return int(float(value))
        except (TypeError, ValueError):
            return default

    def _add_step(self) -> None:
        index = self.selected_index + 1 if self.selected_index is not None else len(self.template["steps"])
        self.template["steps"].insert(index, {"type": "delay", "label": "新延时", "delay_ms": 200, "probability": 1.0})
        self._refresh_step_list()
        self.step_list.selection_set(index)
        self._on_step_select()

    def _copy_step(self) -> None:
        step = self._current_step()
        if step is None or self.selected_index is None:
            return
        self.template["steps"].insert(self.selected_index + 1, copy.deepcopy(step))
        self._refresh_step_list()
        self.step_list.selection_set(self.selected_index + 1)
        self._on_step_select()

    def _delete_step(self) -> None:
        if self.selected_index is None:
            return
        if self.selected_index < 2 and self._has_starter_prefix():
            messagebox.showinfo("保留基础步骤", "前两步用于进入 BASIC 和基础姿态，不能删除。")
            return
        del self.template["steps"][self.selected_index]
        self.selected_index = min(self.selected_index, len(self.template["steps"]) - 1)
        self._refresh_step_list()
        if self.selected_index >= 0:
            self.step_list.selection_set(self.selected_index)
            self._on_step_select()
        else:
            self._clear_editor()

    def _move_step(self, delta: int) -> None:
        if self.selected_index is None:
            return
        new_index = self.selected_index + delta
        if not (0 <= new_index < len(self.template["steps"])):
            return
        if self._has_starter_prefix() and (self.selected_index < 2 or new_index < 2):
            messagebox.showinfo("保留基础步骤", "前两步用于进入 BASIC 和基础姿态，不能移动或插入到它们前面。")
            return
        steps = self.template["steps"]
        steps[self.selected_index], steps[new_index] = steps[new_index], steps[self.selected_index]
        self.selected_index = new_index
        self._refresh_step_list()
        self.step_list.selection_set(new_index)
        self._on_step_select()

    def _has_starter_prefix(self) -> bool:
        steps = self.template.get("steps", [])
        return len(steps) >= 2 and steps[0].get("type") == "basic_mode" and steps[1].get("type") == "default_pose"

    def _add_item_dialog(self) -> None:
        self._item_dialog()

    def _edit_item_dialog(self) -> None:
        if self.items_tree is None:
            return
        selection = self.items_tree.selection()
        if not selection:
            return
        values = self.items_tree.item(selection[0], "values")
        self._item_dialog(selection[0], values)

    def _item_dialog(self, row_id: str | None = None, values: Any = None) -> None:
        step = self._current_step()
        names = {"pose": POSE_NAMES, "joint": JOINT_NAMES, "foot": FOOT_NAMES}.get(step.get("type") if step else "", POSE_NAMES)
        dialog = Toplevel(self.root)
        dialog.title("参数项")
        vars_ = {
            "name": StringVar(value=values[0] if values else names[0]),
            "min": StringVar(value=str(values[1]) if values else "0"),
            "max": StringVar(value=str(values[2]) if values else "0"),
        }
        Label(dialog, text="name").grid(row=0, column=0, sticky="w", padx=8, pady=4)
        ttk.Combobox(dialog, textvariable=vars_["name"], values=names, width=22).grid(row=0, column=1, padx=8, pady=4)
        for row, key in enumerate(["min", "max"], start=1):
            Label(dialog, text=key).grid(row=row, column=0, sticky="w", padx=8, pady=4)
            Entry(dialog, textvariable=vars_[key], width=24).grid(row=row, column=1, padx=8, pady=4)

        def apply() -> None:
            vals = (vars_["name"].get(), vars_["min"].get(), vars_["max"].get())
            if self.items_tree is None:
                return
            if row_id:
                self.items_tree.item(row_id, values=vals)
            else:
                self.items_tree.insert("", END, values=vals)
            dialog.destroy()

        Button(dialog, text="确定", command=apply).grid(row=3, column=0, columnspan=2, pady=8)

    def _delete_item(self) -> None:
        if self.items_tree is None:
            return
        for row_id in self.items_tree.selection():
            self.items_tree.delete(row_id)

    def _add_choice_dialog(self) -> None:
        step = self._current_step()
        if step is None or self.choices_list is None:
            return
        choice_values = self._choice_values_for_type(step.get("type", "ear"))
        dialog = Toplevel(self.root)
        dialog.title("候选枚举")
        var = StringVar(value=choice_values[0] if choice_values else "")
        ttk.Combobox(dialog, textvariable=var, values=choice_values, width=36).pack(padx=8, pady=8)

        def apply() -> None:
            self.choices_list.insert(END, var.get())
            dialog.destroy()

        Button(dialog, text="确定", command=apply).pack(pady=(0, 8))

    def _delete_choice(self) -> None:
        if self.choices_list is None:
            return
        for idx in reversed(self.choices_list.curselection()):
            self.choices_list.delete(idx)

    def _choice_values_for_type(self, step_type: str) -> list[str]:
        if step_type == "ear":
            return [name for name in EarAction.__members__]
        if step_type == "expression":
            return [name for name in ExpressionAction.__members__]
        if step_type == "audio":
            return [name for name in Tone.__members__]
        return []

    def _load_json(self) -> None:
        path = filedialog.askopenfilename(initialdir=TEMPLATE_DIR, filetypes=[("JSON", "*.json"), ("All", "*.*")])
        if not path:
            return
        with open(path, "r", encoding="utf-8") as fp:
            self.template = json.load(fp)
        self.current_file_path = Path(path)
        self._update_file_path_label(str(self.current_file_path))
        self._load_template_into_ui()
        self._log(f"[file] loaded {path}")

    def _save_json(self) -> None:
        if self.current_file_path is None:
            self._save_json_as()
            return
        self._write_json(self.current_file_path)

    def _save_json_as(self) -> None:
        TEMPLATE_DIR.mkdir(parents=True, exist_ok=True)
        path = filedialog.asksaveasfilename(
            initialdir=TEMPLATE_DIR,
            initialfile="surprised_recoil_custom.json",
            defaultextension=".json",
            filetypes=[("JSON", "*.json")],
        )
        if not path:
            return
        self.current_file_path = Path(path)
        self._write_json(self.current_file_path)

    def _write_json(self, path: Path) -> None:
        self._apply_editor()
        if hasattr(self, "seed_var"):
            self.template["seed"] = self.seed_var.get().strip()
        with open(path, "w", encoding="utf-8") as fp:
            json.dump(self.template, fp, ensure_ascii=False, indent=2)
            fp.write("\n")
        self._update_file_path_label(str(path))
        self._log(f"[file] saved {path}")

    def _update_file_path_label(self, text: str) -> None:
        if hasattr(self, "file_path_var"):
            self.file_path_var.set(text)

    def _scan(self) -> None:
        self._run_worker(self._scan_worker)

    def _scan_worker(self) -> None:
        dog = AiDog()
        try:
            prefix = self.prefix_var.get()
            self._log(f"[scan] prefix={prefix!r}")
            devices = dog.scan(prefix)
            if not devices:
                self._log("[scan] no matching devices")
                return
            for idx, (name, address) in enumerate(devices, start=1):
                self._log(f"[scan] {idx}. {name} [{address}]")
            self.address_var.set(devices[0][1])
        finally:
            dog.shutdown()

    def _connect(self) -> None:
        self._run_worker(self._connect_worker)

    def _connect_worker(self) -> None:
        if self.dog is not None and self.dog.is_connected:
            self._log("[connect] already connected")
            return
        self.dog = AiDog()
        address = self.address_var.get().strip()
        if address:
            self._log(f"[connect] address={address}")
            self.dog.connect(address=address)
        else:
            prefix = self.prefix_var.get().strip() or "Gogobot"
            self._log(f"[connect] prefix={prefix}")
            self.dog.connect(prefix)
        self._log("[connect] connected")

    def _disconnect(self) -> None:
        if self.dog is not None:
            if self.dog.is_connected:
                self.dog.disconnect()
            self.dog.shutdown()
            self.dog = None
        self._log("[connect] disconnected")

    def _reset_robot(self) -> None:
        self._run_worker(lambda: self._with_dog(lambda dog: dog.reset()))

    def _run_selected_step(self) -> None:
        if self.selected_index is None:
            return
        self._run_steps(self.selected_index, self.selected_index + 1)

    def _run_from_selected(self) -> None:
        if self.selected_index is None:
            return
        self._run_steps(self.selected_index, len(self.template["steps"]))

    def _run_all(self) -> None:
        self._run_steps(0, len(self.template["steps"]))

    def _dry_run_all(self) -> None:
        rng = self._rng()
        for idx, step in enumerate(self.template["steps"], start=1):
            sampled = self._sample_step(step, rng)
            self._log(f"[dry-run] {idx:02d} {sampled}")

    def _run_steps(self, start: int, end: int) -> None:
        if self.running:
            self._log("[run] already running")
            return
        self._run_worker(lambda: self._run_steps_worker(start, end))

    def _run_worker(self, target: Any) -> None:
        def wrapped() -> None:
            try:
                target()
            except Exception as exc:
                self._log(f"[error] {exc}")
                self._log(traceback.format_exc())

        threading.Thread(target=wrapped, daemon=True).start()

    def _run_steps_worker(self, start: int, end: int) -> None:
        self.running = True
        try:
            self._with_dog(lambda dog: self._execute_choreography(dog, start, end))
        finally:
            self.running = False

    def _with_dog(self, callback: Any) -> None:
        temp_dog = None
        dog = self.dog
        if dog is None or not dog.is_connected:
            temp_dog = AiDog()
            dog = temp_dog
            address = self.address_var.get().strip()
            if address:
                self._log(f"[connect] temporary address={address}")
                dog.connect(address=address)
            else:
                prefix = self.prefix_var.get().strip() or "Gogobot"
                self._log(f"[connect] temporary prefix={prefix}")
                dog.connect(prefix)
        try:
            callback(dog)
        finally:
            if temp_dog is not None:
                if temp_dog.is_connected:
                    temp_dog.disconnect()
                temp_dog.shutdown()

    def _execute_choreography(self, dog: AiDog, start: int, end: int) -> None:
        rng = self._rng()
        self._log(f"[run] steps {start + 1}-{end}")
        try:
            if start == 0:
                self._reset_pose_state()
            if self.disable_tof_var.get():
                dog.set_tof_enable(False)
                time.sleep(0.1)

            for idx in range(start, end):
                step = self.template["steps"][idx]
                sampled = self._sample_step(step, rng)
                self._log(f"[run] {idx + 1:02d} {sampled['type']} {sampled.get('label', '')}")
                self._execute_step(dog, sampled)
            self._log("[run] completed")
        finally:
            try:
                dog.send_audio(Tone.STOP)
                dog.request_basic_mode()
                if self.disable_tof_var.get():
                    dog.set_tof_enable(True)
            except Exception as exc:
                self._log(f"[cleanup] {exc}")

    def _rng(self) -> random.Random:
        seed = self.seed_var.get().strip()
        if not seed:
            return random.Random()
        try:
            return random.Random(int(seed))
        except ValueError:
            return random.Random(seed)

    def _sample_step(self, step: dict[str, Any], rng: random.Random) -> dict[str, Any]:
        sampled = copy.deepcopy(step)
        probability = float(sampled.get("probability", 1.0))
        sampled["_skip"] = rng.random() > probability
        if sampled.get("type") in ("pose", "joint", "foot"):
            sampled["items"] = [
                {"name": item["name"], "value": self._sample_range(item.get("min", 0), item.get("max", 0), rng)}
                for item in sampled.get("items", [])
            ]
        elif sampled.get("type") == "ear_percentage":
            sampled["value"] = int(round(self._sample_range(sampled.get("min", 0), sampled.get("max", 0), rng)))
        elif sampled.get("type") in ("ear", "expression", "audio"):
            choices = sampled.get("choices", [])
            sampled["choice"] = rng.choice(choices) if choices else ""
        return sampled

    def _sample_range(self, lo: Any, hi: Any, rng: random.Random) -> float:
        lo_f = float(lo)
        hi_f = float(hi)
        if lo_f == hi_f:
            return lo_f
        low, high = (lo_f, hi_f) if lo_f < hi_f else (hi_f, lo_f)
        return rng.uniform(low, high)

    def _execute_step(self, dog: AiDog, step: dict[str, Any]) -> None:
        if step.get("_skip"):
            self._log("[run] skipped by probability")
            return

        step_type = step.get("type")
        if step_type == "basic_mode":
            dog.request_basic_mode()
        elif step_type == "delay":
            pass
        elif step_type == "default_pose":
            dog.default_pose_output(step.get("roll", 0), step.get("pitch", 0), step.get("x", 5), step.get("z", 110))
            self.pose_state = {
                "roll": float(step.get("roll", 0)),
                "pitch": float(step.get("pitch", 0)),
                "cog_x": float(step.get("x", 5)),
                "cog_z": float(step.get("z", 110)),
            }
        elif step_type == "pose":
            self._execute_pose_curve(dog, step)
        elif step_type == "joint":
            self._execute_delta_curve(dog.syn_joint_adjust, step)
        elif step_type == "foot":
            self._execute_delta_curve(dog.syn_foot_adjust, step)
        elif step_type == "ear":
            choice = step.get("choice", "")
            if choice:
                dog.send_ear(EarAction[choice])
        elif step_type == "ear_percentage":
            dog.send_ear_percentage(int(step.get("value", 50)))
        elif step_type == "expression":
            choice = step.get("choice", "")
            if choice:
                dog.send_expression(ExpressionAction[choice])
        elif step_type == "audio":
            choice = step.get("choice", "")
            if choice:
                dog.send_audio(Tone[choice])

        delay_ms = int(step.get("delay_ms", 0))
        if delay_ms > 0:
            time.sleep(delay_ms / 1000.0)

    def _reset_pose_state(self) -> None:
        self.pose_state = {"cog_x": 5.0, "cog_z": 110.0, "roll": 0.0, "pitch": 0.0}

    def _curve_segments(self, curve: str) -> list[tuple[float, float]]:
        if curve == "ease_out":
            return [(0.72, 0.42), (1.0, 0.58)]
        if curve == "ease_in":
            return [(0.28, 0.42), (1.0, 0.58)]
        if curve == "bounce":
            return [(1.10, 0.58), (0.94, 0.18), (1.0, 0.24)]
        if curve == "settle":
            return [(1.0, 0.64), (0.96, 0.16), (1.0, 0.20)]
        return [(1.0, 1.0)]

    def _segment_duration(self, total_ms: int, weight: float) -> int:
        return max(40, int(round(max(1, total_ms) * weight)))

    def _execute_pose_curve(self, dog: AiDog, step: dict[str, Any]) -> None:
        items = step.get("items", [])
        if not items:
            return
        duration = int(step.get("duration_ms", 200))
        start_values = {item["name"]: self.pose_state.get(item["name"], self._pose_baseline(item["name"])) for item in items}
        target_values = {item["name"]: float(item["value"]) for item in items}
        for fraction, weight in self._curve_segments(step.get("curve", "linear")):
            adjust = []
            for name, start in start_values.items():
                target = target_values[name]
                value = start + (target - start) * fraction
                adjust.append((name, self.pose_state.get(name, start), value))
                self.pose_state[name] = value
            segment_ms = self._segment_duration(duration, weight)
            dog.syn_pose_adjust(adjust, segment_ms)
            time.sleep(segment_ms / 1000.0 + 0.02)
        for name, target in target_values.items():
            self.pose_state[name] = target

    def _execute_delta_curve(self, adjust_func: Any, step: dict[str, Any]) -> None:
        items = step.get("items", [])
        if not items:
            return
        duration = int(step.get("duration_ms", 200))
        targets = {item["name"]: float(item["value"]) for item in items}
        previous_fraction = 0.0
        for fraction, weight in self._curve_segments(step.get("curve", "linear")):
            delta_fraction = fraction - previous_fraction
            adjust = [(name, value * delta_fraction) for name, value in targets.items()]
            segment_ms = self._segment_duration(duration, weight)
            adjust_func(adjust, segment_ms)
            time.sleep(segment_ms / 1000.0 + 0.02)
            previous_fraction = fraction

    def _pose_baseline(self, name: str) -> float:
        if name == "cog_x":
            return 5.0
        if name == "cog_z":
            return 110.0
        return 0.0


def main() -> int:
    root = Tk()
    MotionChoreographerApp(root)
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
