"""Activity Manager & Editor Page: browse, search, add, edit, and delete Sunday school activities.

Saving immediately updates SQLite, syncs data/activities.json, and emits `activities_updated`
so the Lesson Planner refreshes its dropdowns right away.
"""

from __future__ import annotations

import uuid
from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QSplitter,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from app.core.recommendation_engine import ACTIVITY_TYPE_LABELS_ZH
from app.database.models import Activity, ActivityMaterial
from app.database.repositories import ActivityRepository
from app.ui.lesson_page import NoWheelComboBox

PREP_DIFF_OPTIONS = ["低", "中", "高"]
ENERGY_OPTIONS = ["靜態", "動態", "混合"]
PARENT_PARTICIPATION_OPTIONS = ["不需要", "可選", "建議"]
STATUS_LABELS_ZH = {
    "approved": "已發布",
    "draft": "草稿",
    "archived": "已封存",
}


def _materials_to_text(materials: list[ActivityMaterial]) -> str:
    lines: list[str] = []
    for m in materials:
        prep = "是" if m.advance_prep else "否"
        lines.append(f"{m.name} | {m.quantity} | {prep}")
    return "\n".join(lines)


def _text_to_materials(raw: str) -> list[ActivityMaterial]:
    materials: list[ActivityMaterial] = []
    for line in raw.splitlines():
        cleaned = line.strip()
        if not cleaned:
            continue
        parts = [p.strip() for p in cleaned.replace("｜", "|").split("|")]
        name = parts[0]
        if not name:
            continue
        quantity = parts[1] if len(parts) >= 2 and parts[1] else "適量"
        prep_token = parts[2].lower() if len(parts) >= 3 else ""
        advance_prep = prep_token in {"是", "true", "1", "y", "yes", "需提前準備", "提前"}
        materials.append(ActivityMaterial(name=name, quantity=quantity, advance_prep=advance_prep))
    return materials


def _split_csv(raw: str) -> list[str]:
    normalized = raw.replace("，", ",").replace("、", ",")
    return [item.strip() for item in normalized.split(",") if item.strip()]


class ActivitiesPage(QWidget):
    """In-app Activity Library browser & editor for teachers."""

    activities_updated = Signal()

    def __init__(self, activity_repo: ActivityRepository, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._activity_repo = activity_repo
        self._all_activities: list[Activity] = []
        self._current_activity_id: Optional[str] = None
        self._is_new_mode: bool = False
        self._build_ui()
        self.refresh_list()

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # Header
        header = QWidget()
        h_layout = QVBoxLayout(header)
        h_layout.setContentsMargins(24, 18, 24, 10)
        h_layout.setSpacing(4)
        title = QLabel("活動管理與編輯")
        title.setObjectName("TitleLabel")
        subtitle = QLabel("可直接查看、修改、新增或刪除活動；按下「儲存並套用」後會立即更新教案產生器與活動檔")
        subtitle.setObjectName("SubtitleLabel")
        h_layout.addWidget(title)
        h_layout.addWidget(subtitle)
        outer.addWidget(header)

        # Main splitter: Left list / Right form
        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setContentsMargins(24, 0, 24, 12)

        # --- Left Pane: Search, Filter, List ---
        left_card = QFrame()
        left_card.setObjectName("Card")
        left_card.setMinimumWidth(290)
        left_card.setMaximumWidth(400)
        l_layout = QVBoxLayout(left_card)
        l_layout.setContentsMargins(14, 14, 14, 14)
        l_layout.setSpacing(10)

        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("搜尋名稱、主題、材料或步驟…")
        self.search_edit.textChanged.connect(self._apply_filter)
        l_layout.addWidget(self.search_edit)

        filter_row = QHBoxLayout()
        self.type_filter_combo = NoWheelComboBox()
        self.type_filter_combo.addItem("全部類型", None)
        for key, label in ACTIVITY_TYPE_LABELS_ZH.items():
            self.type_filter_combo.addItem(label, key)
        self.type_filter_combo.currentIndexChanged.connect(self._apply_filter)
        filter_row.addWidget(self.type_filter_combo, 1)

        self.new_btn = QPushButton("＋ 新增活動")
        self.new_btn.clicked.connect(self._on_new_activity)
        filter_row.addWidget(self.new_btn)
        l_layout.addLayout(filter_row)

        self.status_filter_combo = NoWheelComboBox()
        self.status_filter_combo.addItem("全部狀態（含草稿）", None)
        for key, label in STATUS_LABELS_ZH.items():
            self.status_filter_combo.addItem(label, key)
        self.status_filter_combo.currentIndexChanged.connect(self._apply_filter)
        l_layout.addWidget(self.status_filter_combo)

        self.count_label = QLabel("共 0 筆活動")
        self.count_label.setObjectName("SubtitleLabel")
        l_layout.addWidget(self.count_label)

        self.activity_list = QListWidget()
        self.activity_list.currentItemChanged.connect(self._on_list_selection_changed)
        l_layout.addWidget(self.activity_list, 1)

        splitter.addWidget(left_card)

        # --- Right Pane: Scrollable Editor Form ---
        right_scroll = QScrollArea()
        right_scroll.setWidgetResizable(True)
        right_scroll.setFrameShape(QFrame.Shape.NoFrame)

        right_card = QFrame()
        right_card.setObjectName("Card")
        r_layout = QVBoxLayout(right_card)
        r_layout.setContentsMargins(20, 16, 20, 20)
        r_layout.setSpacing(12)

        self.mode_badge = QLabel("請從左側選擇一個活動開始編輯")
        self.mode_badge.setObjectName("SectionBadge")
        self.mode_badge.setMinimumWidth(260)
        r_layout.addWidget(self.mode_badge)

        form = QFormLayout()
        form.setVerticalSpacing(10)
        form.setHorizontalSpacing(14)

        self.id_edit = QLineEdit()
        self.id_edit.setReadOnly(True)
        form.addRow("活動代碼：", self.id_edit)

        self.title_edit = QLineEdit()
        self.title_edit.setPlaceholderText("例如：小綿羊聽聲音找牧羊人")
        form.addRow("活動名稱 *：", self.title_edit)

        self.type_combo = NoWheelComboBox()
        for key, label in ACTIVITY_TYPE_LABELS_ZH.items():
            self.type_combo.addItem(label, key)
        form.addRow("活動類型：", self.type_combo)

        status_row = QHBoxLayout()
        self.status_combo = NoWheelComboBox()
        for key, label in STATUS_LABELS_ZH.items():
            self.status_combo.addItem(label, key)
        self.quarter_edit = QLineEdit()
        self.quarter_edit.setPlaceholderText("例如：core 或 2027_Q1")
        self.quarter_edit.setMaximumWidth(160)
        status_row.addWidget(QLabel("狀態："))
        status_row.addWidget(self.status_combo)
        status_row.addSpacing(16)
        status_row.addWidget(QLabel("所屬季度／核心："))
        status_row.addWidget(self.quarter_edit)
        status_row.addStretch(1)
        form.addRow("發布管理：", status_row)

        # Time row
        time_row = QHBoxLayout()
        self.duration_spin = QSpinBox()
        self.duration_spin.setRange(1, 120)
        self.duration_spin.setSuffix(" 分鐘")
        self.prep_spin = QSpinBox()
        self.prep_spin.setRange(0, 180)
        self.prep_spin.setSuffix(" 分鐘")
        time_row.addWidget(QLabel("活動時間："))
        time_row.addWidget(self.duration_spin)
        time_row.addSpacing(16)
        time_row.addWidget(QLabel("備課時間："))
        time_row.addWidget(self.prep_spin)
        time_row.addStretch(1)
        form.addRow("時間設定：", time_row)

        # Traits row
        traits_row = QHBoxLayout()
        self.prep_diff_combo = NoWheelComboBox()
        self.prep_diff_combo.addItems(PREP_DIFF_OPTIONS)
        self.energy_combo = NoWheelComboBox()
        self.energy_combo.addItems(ENERGY_OPTIONS)
        self.parent_combo = NoWheelComboBox()
        self.parent_combo.addItems(PARENT_PARTICIPATION_OPTIONS)
        traits_row.addWidget(QLabel("準備難度："))
        traits_row.addWidget(self.prep_diff_combo)
        traits_row.addSpacing(12)
        traits_row.addWidget(QLabel("動靜屬性："))
        traits_row.addWidget(self.energy_combo)
        traits_row.addSpacing(12)
        traits_row.addWidget(QLabel("家長參與："))
        traits_row.addWidget(self.parent_combo)
        traits_row.addStretch(1)
        form.addRow("活動屬性：", traits_row)

        # Kids & Age row
        kids_row = QHBoxLayout()
        self.min_kids_spin = QSpinBox()
        self.min_kids_spin.setRange(1, 60)
        self.min_kids_spin.setSuffix(" 人")
        self.max_kids_spin = QSpinBox()
        self.max_kids_spin.setRange(1, 60)
        self.max_kids_spin.setSuffix(" 人")
        self.age_34_cb = QCheckBox("3–4 歲")
        self.age_56_cb = QCheckBox("5–6 歲")
        kids_row.addWidget(self.min_kids_spin)
        kids_row.addWidget(QLabel("～"))
        kids_row.addWidget(self.max_kids_spin)
        kids_row.addSpacing(20)
        kids_row.addWidget(QLabel("適合年齡："))
        kids_row.addWidget(self.age_34_cb)
        kids_row.addWidget(self.age_56_cb)
        kids_row.addStretch(1)
        form.addRow("建議人數：", kids_row)

        self.story_ids_edit = QLineEdit()
        self.story_ids_edit.setPlaceholderText("填 * 代表全部故事適用，或用逗號分隔故事代碼（例如：ot_001, ot_002）")
        form.addRow("適用故事：", self.story_ids_edit)

        self.themes_edit = QLineEdit()
        self.themes_edit.setPlaceholderText("逗號分隔，例如：愛, 分享, 順服, 感恩")
        form.addRow("主題標籤：", self.themes_edit)

        self.solo_edit = QLineEdit()
        self.solo_edit.setPlaceholderText("若當天只有一位小朋友，可以怎麼調整玩法？")
        form.addRow("單人替代玩法：", self.solo_edit)

        self.materials_edit = QTextEdit()
        self.materials_edit.setMinimumHeight(88)
        self.materials_edit.setPlaceholderText(
            "每行一項材料，格式：名稱 | 數量 | 是或否（是否需提前準備）\n"
            "例如：彩色絲巾 | 每人1條 | 否"
        )
        form.addRow("所需材料：\n（名稱|數量|提前）", self.materials_edit)

        self.steps_edit = QTextEdit()
        self.steps_edit.setMinimumHeight(130)
        self.steps_edit.setPlaceholderText("每行一個帶領步驟，不需要自己打編號")
        form.addRow("帶領步驟：\n（每行一步）", self.steps_edit)

        self.safety_edit = QTextEdit()
        self.safety_edit.setMinimumHeight(70)
        self.safety_edit.setPlaceholderText("例如：提醒孩子輕輕傳遞、注意地面防滑")
        form.addRow("自制力與\n安全提醒：", self.safety_edit)

        r_layout.addLayout(form)
        r_layout.addStretch(1)

        right_scroll.setWidget(right_card)
        splitter.addWidget(right_scroll)
        splitter.setSizes([320, 800])

        outer.addWidget(splitter, 1)

        # Sticky bottom action bar
        bottom_bar = QFrame()
        bottom_bar.setObjectName("BottomActionBar")
        b_row = QHBoxLayout(bottom_bar)
        b_row.setContentsMargins(24, 12, 24, 12)
        b_row.setSpacing(12)

        self.delete_btn = QPushButton("刪除活動")
        self.delete_btn.setProperty("secondary", True)
        self.delete_btn.setMinimumHeight(40)
        self.delete_btn.clicked.connect(self._on_delete_activity)

        self.revert_btn = QPushButton("還原變更")
        self.revert_btn.setProperty("secondary", True)
        self.revert_btn.setMinimumHeight(40)
        self.revert_btn.clicked.connect(self._on_revert_changes)

        self.approve_btn = QPushButton("核准發布")
        self.approve_btn.setProperty("secondary", True)
        self.approve_btn.setMinimumHeight(40)
        self.approve_btn.clicked.connect(self._on_approve_activity)

        self.save_btn = QPushButton("儲存並套用")
        self.save_btn.setMinimumHeight(40)
        self.save_btn.clicked.connect(self._on_save_activity)

        b_row.addWidget(self.delete_btn)
        b_row.addWidget(self.revert_btn)
        b_row.addStretch(1)
        b_row.addWidget(self.approve_btn)
        b_row.addWidget(self.save_btn)
        outer.addWidget(bottom_bar)

    def refresh_list(self, select_id: Optional[str] = None) -> None:
        self._all_activities = self._activity_repo.list_activities(include_drafts=True)
        self._apply_filter(select_id=select_id)

    def _apply_filter(self, _value: object = None, select_id: Optional[str] = None) -> None:
        target_id = select_id if select_id is not None else self._current_activity_id
        keyword = self.search_edit.text().strip().lower()
        selected_type = self.type_filter_combo.currentData()
        selected_status = self.status_filter_combo.currentData()

        filtered: list[Activity] = []
        for act in self._all_activities:
            if selected_type and act.activity_type != selected_type:
                continue
            if selected_status and act.status != selected_status:
                continue
            if keyword:
                haystack = " ".join(
                    [
                        act.id,
                        act.title_zh,
                        ACTIVITY_TYPE_LABELS_ZH.get(act.activity_type, act.activity_type),
                        STATUS_LABELS_ZH.get(act.status, act.status),
                        act.quarter_tag,
                        " ".join(act.themes),
                        " ".join(m.name for m in act.materials),
                        " ".join(act.steps),
                    ]
                ).lower()
                if keyword not in haystack:
                    continue
            filtered.append(act)

        self.activity_list.blockSignals(True)
        self.activity_list.clear()
        selected_row = -1
        for idx, act in enumerate(filtered):
            type_zh = ACTIVITY_TYPE_LABELS_ZH.get(act.activity_type, act.activity_type)
            status_prefix = f"[{STATUS_LABELS_ZH.get(act.status, act.status)}] " if act.status != "approved" else ""
            item = QListWidgetItem(f"{status_prefix}[{type_zh}] {act.title_zh}")
            item.setData(Qt.ItemDataRole.UserRole, act.id)
            self.activity_list.addItem(item)
            if target_id and act.id == target_id:
                selected_row = idx
        self.activity_list.blockSignals(False)

        self.count_label.setText(f"顯示 {len(filtered)} / 共 {len(self._all_activities)} 筆活動")

        if selected_row >= 0:
            self.activity_list.setCurrentRow(selected_row)
        elif filtered and not self._is_new_mode:
            self.activity_list.setCurrentRow(0)
        elif not filtered and not self._is_new_mode:
            self._clear_form_empty()

    def _clear_form_empty(self) -> None:
        self._current_activity_id = None
        self.mode_badge.setText("目前沒有符合條件的活動")
        self.id_edit.clear()
        self.title_edit.clear()
        self.story_ids_edit.setText("*")
        self.themes_edit.clear()
        self.solo_edit.clear()
        self.materials_edit.clear()
        self.steps_edit.clear()
        self.safety_edit.clear()
        self.delete_btn.setEnabled(False)
        self.approve_btn.setEnabled(False)

    def _load_activity_into_form(self, act: Activity) -> None:
        self._is_new_mode = False
        self._current_activity_id = act.id
        status_zh = STATUS_LABELS_ZH.get(act.status, act.status)
        self.mode_badge.setText(f"編輯活動｜{act.title_zh}（{status_zh}／{act.quarter_tag}）")
        self.id_edit.setText(act.id)
        self.title_edit.setText(act.title_zh)

        type_idx = self.type_combo.findData(act.activity_type)
        self.type_combo.setCurrentIndex(type_idx if type_idx >= 0 else 0)
        status_idx = self.status_combo.findData(act.status)
        self.status_combo.setCurrentIndex(status_idx if status_idx >= 0 else 0)
        self.quarter_edit.setText(act.quarter_tag or "core")

        self.duration_spin.setValue(max(1, act.duration_minutes))
        self.prep_spin.setValue(max(0, act.prep_minutes))

        self.prep_diff_combo.setCurrentText(act.prep_difficulty if act.prep_difficulty in PREP_DIFF_OPTIONS else "低")
        self.energy_combo.setCurrentText(act.energy_level if act.energy_level in ENERGY_OPTIONS else "混合")
        self.parent_combo.setCurrentText(
            act.parent_participation if act.parent_participation in PARENT_PARTICIPATION_OPTIONS else "不需要"
        )

        self.min_kids_spin.setValue(max(1, act.min_kids))
        self.max_kids_spin.setValue(max(act.min_kids, act.max_kids))
        self.age_34_cb.setChecked("3-4" in act.age_groups)
        self.age_56_cb.setChecked("5-6" in act.age_groups)

        self.story_ids_edit.setText(", ".join(act.story_ids) if act.story_ids else "*")
        self.themes_edit.setText(", ".join(act.themes))
        self.solo_edit.setText(act.solo_child_alternative)
        self.materials_edit.setPlainText(_materials_to_text(act.materials))
        self.steps_edit.setPlainText("\n".join(act.steps))
        self.safety_edit.setPlainText(act.safety_notes)
        self.delete_btn.setEnabled(True)
        self.approve_btn.setEnabled(act.status != "approved")

    def _on_list_selection_changed(
        self,
        current: Optional[QListWidgetItem],
        _previous: Optional[QListWidgetItem],
    ) -> None:
        if not current:
            return
        act_id = current.data(Qt.ItemDataRole.UserRole)
        if not act_id:
            return
        act = self._activity_repo.get_activity(str(act_id))
        if act:
            self._load_activity_into_form(act)

    def _on_new_activity(self) -> None:
        self._is_new_mode = True
        new_id = f"act_custom_{uuid.uuid4().hex[:6]}"
        self._current_activity_id = new_id
        self.activity_list.clearSelection()

        self.mode_badge.setText("新增活動（填寫完成後請按「儲存並套用」）")
        self.id_edit.setText(new_id)
        self.title_edit.clear()
        self.type_combo.setCurrentIndex(0)
        draft_idx = self.status_combo.findData("draft")
        self.status_combo.setCurrentIndex(draft_idx if draft_idx >= 0 else 0)
        self.quarter_edit.setText("core")
        self.approve_btn.setEnabled(False)
        self.duration_spin.setValue(10)
        self.prep_spin.setValue(5)
        self.prep_diff_combo.setCurrentText("低")
        self.energy_combo.setCurrentText("混合")
        self.parent_combo.setCurrentText("不需要")
        self.min_kids_spin.setValue(2)
        self.max_kids_spin.setValue(12)
        self.age_34_cb.setChecked(True)
        self.age_56_cb.setChecked(True)
        self.story_ids_edit.setText("*")
        self.themes_edit.clear()
        self.solo_edit.clear()
        self.materials_edit.clear()
        self.steps_edit.clear()
        self.safety_edit.clear()
        self.delete_btn.setEnabled(False)
        self.title_edit.setFocus()

    def _on_revert_changes(self) -> None:
        if self._is_new_mode:
            self._on_new_activity()
            return
        if not self._current_activity_id:
            return
        act = self._activity_repo.get_activity(self._current_activity_id)
        if act:
            self._load_activity_into_form(act)

    def _build_activity_from_form(self) -> Optional[Activity]:
        title = self.title_edit.text().strip()
        if not title:
            QMessageBox.warning(self, "欄位未填寫", "請先填寫「活動名稱」。")
            self.title_edit.setFocus()
            return None

        act_id = self.id_edit.text().strip()
        if not act_id:
            act_id = f"act_custom_{uuid.uuid4().hex[:6]}"
            self.id_edit.setText(act_id)

        min_kids = self.min_kids_spin.value()
        max_kids = self.max_kids_spin.value()
        if min_kids > max_kids:
            QMessageBox.warning(self, "人數設定有誤", "建議最少人數不能大於最多人數。")
            return None

        age_groups: list[str] = []
        if self.age_34_cb.isChecked():
            age_groups.append("3-4")
        if self.age_56_cb.isChecked():
            age_groups.append("5-6")
        if not age_groups:
            age_groups = ["3-4", "5-6"]

        story_ids = _split_csv(self.story_ids_edit.text()) or ["*"]
        themes = _split_csv(self.themes_edit.text())
        materials = _text_to_materials(self.materials_edit.toPlainText())
        steps = [s.strip() for s in self.steps_edit.toPlainText().splitlines() if s.strip()]

        return Activity(
            id=act_id,
            title_zh=title,
            activity_type=str(self.type_combo.currentData() or "story_interaction"),
            story_ids=story_ids,
            themes=themes,
            age_groups=age_groups,
            duration_minutes=self.duration_spin.value(),
            min_kids=min_kids,
            max_kids=max_kids,
            prep_minutes=self.prep_spin.value(),
            prep_difficulty=self.prep_diff_combo.currentText(),
            energy_level=self.energy_combo.currentText(),
            parent_participation=self.parent_combo.currentText(),
            solo_child_alternative=self.solo_edit.text().strip(),
            materials=materials,
            steps=steps,
            safety_notes=self.safety_edit.toPlainText().strip(),
            status=str(self.status_combo.currentData() or "approved"),
            quarter_tag=self.quarter_edit.text().strip() or "core",
            source_pack=self.quarter_edit.text().strip() or "core",
        )

    def _on_approve_activity(self) -> None:
        if self._is_new_mode or not self._current_activity_id:
            return
        approved_idx = self.status_combo.findData("approved")
        if approved_idx >= 0:
            self.status_combo.setCurrentIndex(approved_idx)
        self._on_save_activity()

    def _on_save_activity(self) -> None:
        activity = self._build_activity_from_form()
        if not activity:
            return

        try:
            self._activity_repo.upsert_activity(activity)
            json_path = self._activity_repo.export_activities_to_json()
        except Exception as exc:
            QMessageBox.warning(self, "儲存失敗", f"儲存活動時發生錯誤：\n{exc}")
            return

        was_new = self._is_new_mode
        self._is_new_mode = False
        self.refresh_list(select_id=activity.id)
        self.activities_updated.emit()

        action_word = "新增" if was_new else "更新"
        status_zh = STATUS_LABELS_ZH.get(activity.status, activity.status)
        QMessageBox.information(
            self,
            "已儲存並套用",
            f"已{action_word}活動《{activity.title_zh}》（狀態：{status_zh}）！\n"
            f"• 程式資料庫與「教案產生器與匯出」選單已即時更新\n"
            f"• 核心活動檔已同步：{json_path.name}",
        )

    def _on_delete_activity(self) -> None:
        if self._is_new_mode or not self._current_activity_id:
            return
        act_id = self._current_activity_id
        title = self.title_edit.text().strip() or act_id

        reply = QMessageBox.question(
            self,
            "確認刪除活動",
            f"確定要刪除活動《{title}》嗎？\n刪除後會立即更新資料庫與活動清單檔。",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        try:
            self._activity_repo.delete_activity(act_id)
            self._activity_repo.export_activities_to_json()
        except Exception as exc:
            QMessageBox.warning(self, "刪除失敗", f"刪除活動時發生錯誤：\n{exc}")
            return

        self._current_activity_id = None
        self.refresh_list()
        self.activities_updated.emit()
        QMessageBox.information(self, "已刪除", f"已刪除活動《{title}》。")
