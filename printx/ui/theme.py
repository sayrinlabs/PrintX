# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Sayrin Labs - info@sayrin.com
"""Nexus-style theme: deep green gradient, glass cards, mint accent. Dark and light variants."""
from __future__ import annotations

from PySide6.QtGui import QColor

THEMES = {
    "dark": dict(
        bg1="#0e3b2f", bg2="#06201a", bg3="#030d0a",
        side="rgba(255,255,255,0.045)", card="rgba(255,255,255,0.05)", line="rgba(255,255,255,0.08)",
        input="rgba(255,255,255,0.07)", text="#e9f4ef", muted="#8aa69a", accent="#22c27f", accent_h="#2bd68e",
        nav_on="rgba(46,204,143,0.20)", hover="rgba(255,255,255,0.07)", canvas="#08241c", paper_edge="#7a8f86",
        ok="#2e9e4f", warn="#e0a100", bad="#d13438", popup="#0d2b23", pill_ok="#6fe3a0",
    ),
    "light": dict(
        bg1="#eaf5ef", bg2="#f4faf7", bg3="#ffffff",
        side="rgba(255,255,255,0.85)", card="rgba(255,255,255,0.9)", line="rgba(0,0,0,0.09)",
        input="rgba(0,0,0,0.04)", text="#10261e", muted="#5d786c", accent="#1ea872", accent_h="#22bd82",
        nav_on="rgba(30,168,114,0.16)", hover="rgba(0,0,0,0.05)", canvas="#dbe9e1", paper_edge="#8da398",
        ok="#2e9e4f", warn="#b07d00", bad="#d13438", popup="#ffffff", pill_ok="#14683c",
    ),
}


def colors(name: str) -> dict:
    return THEMES.get(name, THEMES["dark"])


def qcolor(name: str, key: str) -> QColor:
    c = colors(name)[key]
    return QColor(c)


def stylesheet(name: str) -> str:
    t = colors(name)
    return f"""
* {{ font-family: "Inter", "Segoe UI", "Helvetica Neue", "Noto Sans", sans-serif; font-size: 13px; color: {t['text']}; }}
QMainWindow, QDialog {{ background: qlineargradient(x1:0,y1:0,x2:1,y2:1, stop:0 {t['bg1']}, stop:0.55 {t['bg2']}, stop:1 {t['bg3']}); }}
#root {{ background: qlineargradient(x1:0,y1:0,x2:1,y2:1, stop:0 {t['bg1']}, stop:0.55 {t['bg2']}, stop:1 {t['bg3']}); }}
QWidget {{ background: transparent; }}
QToolTip {{ background: {t['popup']}; color: {t['text']}; border: 1px solid {t['line']}; padding: 4px; }}

#sidebar, .Card, #card {{ background: {t['side']}; border: 1px solid {t['line']}; border-radius: 18px; }}
#card {{ background: {t['card']}; }}
#logo {{ font-size: 20px; font-weight: 800; letter-spacing: 3px; color: {t['text']}; }}
#logoSub {{ color: {t['muted']}; font-size: 11px; }}
#title {{ font-size: 24px; font-weight: 700; }}
#subtitle {{ color: {t['muted']}; font-size: 12px; }}
#section {{ color: {t['muted']}; font-size: 11px; font-weight: 700; letter-spacing: 1px; }}

QPushButton#nav {{ text-align: left; padding: 9px 14px; border: none; border-radius: 12px; color: {t['muted']}; font-weight: 600; background: transparent; }}
QPushButton#nav:hover {{ background: {t['hover']}; color: {t['text']}; }}
QPushButton#nav:checked {{ background: {t['nav_on']}; color: {t['text']}; }}

QPushButton, QToolButton {{ background: {t['input']}; border: 1px solid {t['line']}; border-radius: 10px; padding: 7px 14px; }}
QPushButton:hover, QToolButton:hover {{ background: {t['hover']}; border-color: {t['accent']}; }}
QPushButton:disabled {{ color: {t['muted']}; }}
QPushButton#primary {{ background: {t['accent']}; border: none; color: white; font-weight: 700; padding: 8px 18px; }}
QPushButton#primary:hover {{ background: {t['accent_h']}; }}
QPushButton#primary:disabled {{ background: {t['input']}; color: {t['muted']}; }}
QToolButton:checked {{ background: {t['nav_on']}; border-color: {t['accent']}; }}

QLineEdit, QPlainTextEdit, QTextEdit, QSpinBox, QDoubleSpinBox, QComboBox {{
    background: {t['input']}; border: 1px solid {t['line']}; border-radius: 10px; padding: 5px 9px;
    selection-background-color: {t['accent']}; selection-color: white; }}
QLineEdit:focus, QPlainTextEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {{ border-color: {t['accent']}; }}
QSpinBox::up-button, QSpinBox::down-button, QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {{ width: 0; border: none; }}
QComboBox::drop-down {{ border: none; width: 22px; }}
QComboBox QAbstractItemView {{ background: {t['popup']}; border: 1px solid {t['line']}; selection-background-color: {t['accent']}; outline: none; }}
QCheckBox {{ spacing: 8px; }}
QCheckBox::indicator {{ width: 16px; height: 16px; border-radius: 5px; border: 1px solid {t['line']}; background: {t['input']}; }}
QCheckBox::indicator:checked {{ background: {t['accent']}; border-color: {t['accent']}; }}
QRadioButton::indicator {{ width: 14px; height: 14px; border-radius: 8px; border: 1px solid {t['line']}; background: {t['input']}; }}
QRadioButton::indicator:checked {{ background: {t['accent']}; border-color: {t['accent']}; }}

QGroupBox {{ border: 1px solid {t['line']}; border-radius: 14px; margin-top: 16px; padding: 12px 8px 8px 8px; background: transparent; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 14px; padding: 0 6px; color: {t['muted']}; font-size: 11px; font-weight: 700; }}

QListWidget {{ background: transparent; border: none; outline: none; }}
QListWidget::item {{ padding: 9px 10px; border-radius: 10px; }}
QListWidget::item:hover {{ background: {t['hover']}; }}
QListWidget::item:selected {{ background: {t['nav_on']}; color: {t['text']}; }}
QTableWidget {{ background: transparent; border: 1px solid {t['line']}; border-radius: 12px; gridline-color: {t['line']}; }}
QHeaderView::section {{ background: {t['input']}; border: none; padding: 6px; color: {t['muted']}; font-weight: 700; }}
QTableWidget::item:selected {{ background: {t['nav_on']}; color: {t['text']}; }}

QProgressBar {{ background: {t['input']}; border: 1px solid {t['line']}; border-radius: 9px; text-align: center; height: 18px; }}
QProgressBar::chunk {{ background: {t['accent']}; border-radius: 8px; }}
QSlider::groove:horizontal {{ height: 6px; border-radius: 3px; background: {t['input']}; }}
QSlider::handle:horizontal {{ background: {t['accent']}; width: 16px; margin: -6px 0; border-radius: 8px; }}
QSlider::sub-page:horizontal {{ background: {t['accent']}; border-radius: 3px; }}

QScrollArea {{ border: none; background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {t['line']}; border-radius: 4px; min-height: 30px; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: {t['line']}; border-radius: 4px; min-width: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}

QLabel#pill {{ border-radius: 11px; padding: 4px 10px; font-size: 11px; font-weight: 600; }}
QLabel#pillOk {{ background: rgba(46,158,79,0.20); color: {t['pill_ok']}; border: 1px solid rgba(46,158,79,0.45); border-radius: 11px; padding: 4px 10px; font-size: 11px; font-weight: 600; }}
QLabel#pillOff {{ background: {t['input']}; color: {t['muted']}; border: 1px solid {t['line']}; border-radius: 11px; padding: 4px 10px; font-size: 11px; font-weight: 600; }}
QLabel#toast {{ background: {t['popup']}; border: 1px solid {t['accent']}; border-radius: 14px; padding: 8px 16px; font-weight: 600; }}
QSplitter::handle {{ background: transparent; }}
QMenu {{ background: {t['popup']}; border: 1px solid {t['line']}; border-radius: 10px; padding: 4px; }}
QMenu::item {{ padding: 6px 18px; border-radius: 6px; }}
QMenu::item:selected {{ background: {t['nav_on']}; }}
"""
