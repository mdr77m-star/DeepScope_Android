# -*- coding: utf-8 -*-
"""DeepScope - Arabic-first Android DNS and HTTPS/SNI diagnostics app."""
__version__ = "1.0.0"

import os
import threading
from pathlib import Path

from kivy.app import App
from kivy.clock import Clock
from kivy.core.clipboard import Clipboard
from kivy.core.window import Window
from kivy.graphics import Color, RoundedRectangle
from kivy.metrics import dp
from kivy.properties import ListProperty
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.checkbox import CheckBox
from kivy.uix.gridlayout import GridLayout
from kivy.uix.image import Image
from kivy.uix.label import Label
from kivy.uix.progressbar import ProgressBar
from kivy.uix.scrollview import ScrollView
from kivy.uix.spinner import Spinner
from kivy.uix.textinput import TextInput
from kivy.utils import get_color_from_hex

from scanner import ScanError, export_csv, report_to_csv, run_scan

try:
    import arabic_reshaper
    from bidi.algorithm import get_display
except Exception:
    arabic_reshaper = None
    get_display = None


BG = "#08111F"
PANEL = "#101D2E"
PANEL_ALT = "#14243A"
BORDER = "#243B55"
TEXT = "#E8F0FA"
MUTED = "#91A4BA"
ACCENT = "#2DE2C5"
BLUE = "#56A9FF"
WARNING = "#F4B860"
RED = "#FF6B78"


def ar(value):
    value = str(value)
    if arabic_reshaper and get_display:
        try:
            return get_display(arabic_reshaper.reshape(value))
        except Exception:
            return value
    return value


def rgba(hex_value, alpha=1):
    color = get_color_from_hex(hex_value)
    return (color[0], color[1], color[2], alpha)


class Panel(BoxLayout):
    bg_color = ListProperty(rgba(PANEL))
    line_color = ListProperty(rgba(BORDER))

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        with self.canvas.before:
            Color(*self.line_color)
            self._border = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(18)])
            Color(*self.bg_color)
            self._rect = RoundedRectangle(pos=(self.x + dp(1), self.y + dp(1)), size=(max(0, self.width - dp(2)), max(0, self.height - dp(2))), radius=[dp(17)])
        self.bind(pos=self._update_canvas, size=self._update_canvas, bg_color=self._update_colors, line_color=self._update_colors)

    def _update_canvas(self, *_):
        self._border.pos = self.pos
        self._border.size = self.size
        self._rect.pos = (self.x + dp(1), self.y + dp(1))
        self._rect.size = (max(0, self.width - dp(2)), max(0, self.height - dp(2)))

    def _update_colors(self, *_):
        self.canvas.before.clear()
        with self.canvas.before:
            Color(*self.line_color)
            self._border = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(18)])
            Color(*self.bg_color)
            self._rect = RoundedRectangle(pos=(self.x + dp(1), self.y + dp(1)), size=(max(0, self.width - dp(2)), max(0, self.height - dp(2))), radius=[dp(17)])


class ActionButton(Button):
    fill_color = ListProperty(rgba(ACCENT))
    text_color = ListProperty(rgba(BG))

    def __init__(self, **kwargs):
        kwargs.setdefault("background_normal", "")
        kwargs.setdefault("background_down", "")
        kwargs.setdefault("background_color", (0, 0, 0, 0))
        kwargs.setdefault("color", rgba(BG))
        kwargs.setdefault("bold", True)
        super().__init__(**kwargs)
        with self.canvas.before:
            Color(*self.fill_color)
            self._button_rect = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(14)])
        self.bind(pos=self._update_rect, size=self._update_rect, state=self._update_state, fill_color=self._update_fill)

    def _update_rect(self, *_):
        self._button_rect.pos = self.pos
        self._button_rect.size = self.size

    def _update_state(self, *_):
        self.opacity = 0.72 if self.state == "down" else 1

    def _update_fill(self, *_):
        self.canvas.before.clear()
        with self.canvas.before:
            Color(*self.fill_color)
            self._button_rect = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(14)])


class SmallLabel(Label):
    def __init__(self, **kwargs):
        kwargs.setdefault("color", rgba(TEXT))
        kwargs.setdefault("font_size", "13sp")
        kwargs.setdefault("halign", "right")
        kwargs.setdefault("valign", "middle")
        kwargs.setdefault("size_hint_y", None)
        kwargs.setdefault("height", dp(26))
        super().__init__(**kwargs)
        self.bind(size=self._fit_text)
        self._fit_text()

    def _fit_text(self, *_):
        self.text_size = (max(0, self.width - dp(4)), None)


class DeepScopeApp(App):
    title = "DeepScope"

    def build(self):
        Window.clearcolor = rgba(BG)
        try:
            Window.softinput_mode = "below_target"
        except Exception:
            pass
        self.report = None
        self.busy = False
        self.result_cards = []

        root = BoxLayout(orientation="vertical", padding=[dp(16), dp(12), dp(16), dp(10)], spacing=dp(10))
        root.add_widget(self._build_header())

        scroll = ScrollView(do_scroll_x=False, bar_width=dp(3), scroll_type=["bars", "content"])
        content = BoxLayout(orientation="vertical", spacing=dp(12), size_hint_y=None, padding=[0, dp(2), 0, dp(14)])
        content.bind(minimum_height=content.setter("height"))

        content.add_widget(self._build_intro())
        content.add_widget(self._build_scope_form())
        content.add_widget(self._build_progress_panel())
        content.add_widget(self._build_results_panel())
        content.add_widget(self._build_footer_note())
        scroll.add_widget(content)
        root.add_widget(scroll)

        return root

    def _build_header(self):
        header = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(62), spacing=dp(11))
        logo_path = str(Path(__file__).parent / "assets" / "icon.png")
        logo = Image(source=logo_path, size_hint=(None, None), size=(dp(52), dp(52)), allow_stretch=True, keep_ratio=True)
        header.add_widget(logo)
        brand = BoxLayout(orientation="vertical", spacing=0)
        brand.add_widget(Label(text="DeepScope", bold=True, font_size="22sp", color=rgba(TEXT), halign="left", valign="bottom", size_hint_y=0.62, text_size=(None, None)))
        brand.add_widget(Label(text="DNS INTELLIGENCE  /  TLS LAB", font_size="9sp", color=rgba(MUTED), halign="left", valign="top", size_hint_y=0.38, text_size=(None, None)))
        header.add_widget(brand)
        header.add_widget(Label(text="AUTHORIZED\nSCOPE", font_size="9sp", bold=True, color=rgba(ACCENT), halign="right", valign="middle", size_hint=(None, 1), width=dp(86)))
        return header

    def _build_intro(self):
        panel = Panel(orientation="vertical", padding=[dp(17), dp(14), dp(17), dp(14)], spacing=dp(4), size_hint_y=None, height=dp(126))
        title = Label(text=ar("اكتشاف عميق للنطاقات الفرعية"), color=rgba(TEXT), bold=True, font_size="18sp", halign="right", valign="middle", size_hint_y=None, height=dp(34))
        title.bind(size=lambda obj, *_: setattr(obj, "text_size", (obj.width, None)))
        subtitle = Label(text=ar("اجمع المضيفات من سجلات الشهادات، وافحص DNS و TLS/SNI ضمن نطاق تملكه أو لديك تصريح بفحصه."), color=rgba(MUTED), font_size="12sp", halign="right", valign="top")
        subtitle.bind(size=lambda obj, *_: setattr(obj, "text_size", (obj.width, None)))
        panel.add_widget(title)
        panel.add_widget(subtitle)
        return panel

    def _field_label(self, text):
        label = SmallLabel(text=ar(text), color=rgba(MUTED), font_size="12sp", height=dp(23))
        return label

    def _build_scope_form(self):
        panel = Panel(orientation="vertical", padding=[dp(15), dp(14), dp(15), dp(14)], spacing=dp(8), size_hint_y=None, height=dp(430))
        panel.add_widget(self._field_label("النطاق الجذري"))
        self.domain_input = TextInput(
            hint_text="example.com", multiline=False, size_hint_y=None, height=dp(48),
            background_normal="", background_active="", background_color=rgba(PANEL_ALT),
            foreground_color=rgba(TEXT), hint_text_color=rgba(MUTED), cursor_color=rgba(ACCENT),
            padding=[dp(13), dp(13), dp(13), dp(10)], font_size="16sp",
        )
        panel.add_widget(self.domain_input)

        panel.add_widget(self._field_label("عمق البحث"))
        self.depth_spinner = Spinner(
            text="2  •  عميق", values=("1  •  أساسي", "2  •  عميق", "3  •  أعمق"),
            size_hint_y=None, height=dp(43), background_normal="", background_color=rgba(PANEL_ALT),
            color=rgba(TEXT), font_size="13sp",
        )
        panel.add_widget(self.depth_spinner)

        panel.add_widget(self._field_label("مضيفات إضافية لاختبار SNI  (اختياري — سطر لكل مضيف)"))
        self.extra_input = TextInput(
            hint_text="vpn.example.com\nedge.example.com", multiline=True, size_hint_y=None, height=dp(68),
            background_normal="", background_active="", background_color=rgba(PANEL_ALT),
            foreground_color=rgba(TEXT), hint_text_color=rgba(MUTED), cursor_color=rgba(ACCENT),
            padding=[dp(12), dp(10), dp(12), dp(8)], font_size="12sp",
        )
        panel.add_widget(self.extra_input)

        options = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(30), spacing=dp(8))
        self.ct_checkbox = CheckBox(active=True, size_hint=(None, 1), width=dp(28), color=rgba(ACCENT))
        options.add_widget(self.ct_checkbox)
        ct_label = Label(text=ar("استخدام سجلات الشهادات العامة (CT)"), color=rgba(TEXT), font_size="11sp", halign="right", valign="middle")
        ct_label.bind(size=lambda obj, *_: setattr(obj, "text_size", (obj.width, None)))
        options.add_widget(ct_label)
        panel.add_widget(options)

        consent = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(31), spacing=dp(8))
        self.auth_checkbox = CheckBox(active=False, size_hint=(None, 1), width=dp(28), color=rgba(ACCENT))
        consent.add_widget(self.auth_checkbox)
        consent_label = Label(text=ar("أؤكد أن لدي ملكية أو تصريحاً لهذا النطاق"), color=rgba(WARNING), font_size="11sp", halign="right", valign="middle")
        consent_label.bind(size=lambda obj, *_: setattr(obj, "text_size", (obj.width, None)))
        consent.add_widget(consent_label)
        panel.add_widget(consent)

        self.scan_button = ActionButton(text=ar("ابدأ الاكتشاف والفحص"), size_hint_y=None, height=dp(48), fill_color=rgba(ACCENT), color=rgba(BG), font_size="14sp")
        self.scan_button.bind(on_release=self.start_scan)
        panel.add_widget(self.scan_button)
        return panel

    def _build_progress_panel(self):
        panel = Panel(orientation="vertical", padding=[dp(14), dp(11), dp(14), dp(11)], spacing=dp(7), size_hint_y=None, height=dp(100))
        row = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(24))
        self.status_label = Label(text=ar("جاهز — أدخل نطاقك لبدء الفحص"), color=rgba(MUTED), font_size="11sp", halign="right", valign="middle")
        self.status_label.bind(size=lambda obj, *_: setattr(obj, "text_size", (obj.width, None)))
        row.add_widget(self.status_label)
        self.progress_label = Label(text="0%", color=rgba(ACCENT), bold=True, font_size="12sp", size_hint=(None, 1), width=dp(48))
        row.add_widget(self.progress_label)
        panel.add_widget(row)
        self.progress = ProgressBar(max=1, value=0, size_hint_y=None, height=dp(8))
        panel.add_widget(self.progress)
        stats = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(29), spacing=dp(8))
        self.stat_total = self._stat_chip("HOSTS  0")
        self.stat_dns = self._stat_chip("DNS  0")
        self.stat_tls = self._stat_chip("TLS  0")
        stats.add_widget(self.stat_total)
        stats.add_widget(self.stat_dns)
        stats.add_widget(self.stat_tls)
        panel.add_widget(stats)
        return panel

    def _stat_chip(self, text):
        return Label(text=text, color=rgba(BLUE), font_size="10sp", bold=True, halign="center", valign="middle")

    def _build_results_panel(self):
        panel = Panel(orientation="vertical", padding=[dp(13), dp(12), dp(13), dp(12)], spacing=dp(9), size_hint_y=None)
        panel.bind(minimum_height=panel.setter("height"))
        top = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(32))
        title = Label(text=ar("نتائج المضيفات"), color=rgba(TEXT), font_size="15sp", bold=True, halign="right", valign="middle")
        title.bind(size=lambda obj, *_: setattr(obj, "text_size", (obj.width, None)))
        top.add_widget(title)
        self.export_button = Button(text="CSV", size_hint=(None, None), size=(dp(65), dp(29)), background_normal="", background_color=rgba(PANEL_ALT), color=rgba(ACCENT), bold=True, disabled=True)
        self.export_button.bind(on_release=self.export_results)
        top.add_widget(self.export_button)
        panel.add_widget(top)
        self.results_hint = Label(text=ar("لم يتم إجراء فحص بعد. ستظهر النتائج هنا مرتبة حسب التوافق الفني."), color=rgba(MUTED), font_size="11sp", halign="right", valign="top", size_hint_y=None, height=dp(45))
        self.results_hint.bind(size=lambda obj, *_: setattr(obj, "text_size", (obj.width, None)))
        panel.add_widget(self.results_hint)
        self.results_grid = GridLayout(cols=1, spacing=dp(7), size_hint_y=None)
        self.results_grid.bind(minimum_height=self.results_grid.setter("height"))
        panel.add_widget(self.results_grid)
        return panel

    def _build_footer_note(self):
        label = Label(
            text=ar("مهم: النسبة تقيس جاهزية HTTPS/TLS للمضيف فقط. لا تقيس نجاح اتصال VPN أو تجاوز حجب الشبكة."),
            color=rgba(WARNING), font_size="10sp", halign="center", valign="middle", size_hint_y=None, height=dp(42),
        )
        label.bind(size=lambda obj, *_: setattr(obj, "text_size", (obj.width, None)))
        return label

    def start_scan(self, *_):
        if self.busy:
            return
        if not self.auth_checkbox.active:
            self._set_status("يجب تأكيد الملكية أو التصريح قبل الفحص.", WARNING)
            return
        domain = self.domain_input.text.strip()
        if not domain:
            self._set_status("أدخل النطاق الجذري أولاً.", WARNING)
            return
        depth = 1
        try:
            depth = int(self.depth_spinner.text[:1])
        except Exception:
            depth = 2
        self.busy = True
        self.scan_button.disabled = True
        self.scan_button.text = ar("جارٍ الفحص…")
        self.export_button.disabled = True
        self.progress.value = 0
        self.progress_label.text = "0%"
        self.results_grid.clear_widgets()
        self.results_hint.text = ar("يتم جمع الأسماء والتحقق منها — قد يتأثر العدد باستجابة سجلات الشهادات و DNS.")
        self._set_status("بدء الاكتشاف ضمن النطاق المحدد…", ACCENT)

        worker = threading.Thread(
            target=self._scan_worker,
            args=(domain, depth, self.extra_input.text, self.ct_checkbox.active),
            daemon=True,
        )
        worker.start()

    def _scan_worker(self, domain, depth, extra, use_ct):
        def progress_callback(done, total, host):
            Clock.schedule_once(lambda dt: self._update_progress(done, total, host), 0)
        try:
            report = run_scan(domain, depth, extra, use_ct, progress_callback)
            Clock.schedule_once(lambda dt: self._finish_scan(report, None), 0)
        except (ScanError, Exception) as exc:
            Clock.schedule_once(lambda dt, message=str(exc): self._finish_scan(None, message), 0)

    def _update_progress(self, done, total, host):
        if total <= 0:
            return
        self.progress.max = total
        self.progress.value = done
        percent = int((done / float(total)) * 100)
        self.progress_label.text = str(percent) + "%"
        self._set_status("فحص: " + host, BLUE)

    def _finish_scan(self, report, error):
        self.busy = False
        self.scan_button.disabled = False
        self.scan_button.text = ar("ابدأ الاكتشاف والفحص")
        if error:
            self._set_status("تعذر إكمال الفحص: " + error, RED)
            self.results_hint.text = ar("تحقق من النطاق والاتصال ثم أعد المحاولة.")
            return
        self.report = report
        total = report["candidate_count"]
        resolved = report["resolved_count"]
        tls = report["tls_count"]
        self.stat_total.text = "HOSTS  " + str(total)
        self.stat_dns.text = "DNS  " + str(resolved)
        self.stat_tls.text = "TLS  " + str(tls)
        self.results_hint.text = ar("تم الفحص خلال {} ثانية — أسماء CT: {} — النتائج الأعلى أولاً.".format(report["elapsed_seconds"], report["ct_count"]))
        self.results_grid.clear_widgets()
        for row in report["results"][:100]:
            self.results_grid.add_widget(self._result_card(row))
        if total > 100:
            self.results_hint.text += ar(" — عُرض أول 100 سجل، ويحتوي ملف CSV على جميع النتائج.")
        self.export_button.disabled = False
        self._set_status("اكتمل الفحص — راجع نتيجة TLS ولا تعتبرها ضماناً لعمل VPN.", ACCENT)

    def _result_card(self, row):
        card = Panel(orientation="horizontal", padding=[dp(10), dp(7), dp(10), dp(7)], spacing=dp(8), size_hint_y=None, height=dp(77))
        card.bg_color = rgba(PANEL_ALT)
        card.line_color = rgba(BORDER)
        left = BoxLayout(orientation="vertical", spacing=dp(1))
        host_label = Label(text=row["host"], color=rgba(TEXT), font_size="12sp", bold=True, halign="left", valign="middle", shorten=True, shorten_from="right")
        host_label.bind(size=lambda obj, *_: setattr(obj, "text_size", (obj.width, None)))
        left.add_widget(host_label)
        ip_text = ", ".join(row.get("ips", [])[:2]) or "No DNS record"
        detail_parts = ["SNI/TLS " + ("OK" if row.get("tls_ok") else "—"), "443 " + ("OPEN" if row.get("tcp_443") else "—"), ip_text]
        if row.get("tls_version") != "—":
            detail_parts.append(str(row.get("tls_version")))
        if row.get("http_status") != "—":
            detail_parts.append("HTTP " + str(row.get("http_status")))
        if row.get("error") and not row.get("tls_ok"):
            detail_parts = [str(row.get("error"))]
        detail = "   •   ".join(detail_parts)
        detail_label = Label(text=detail, color=rgba(MUTED), font_size="9sp", halign="left", valign="middle", shorten=True)
        detail_label.bind(size=lambda obj, *_: setattr(obj, "text_size", (obj.width, None)))
        left.add_widget(detail_label)
        card.add_widget(left)
        score_color = ACCENT if row["score"] >= 80 else (WARNING if row["score"] >= 50 else RED)
        score_box = BoxLayout(orientation="vertical", size_hint=(None, 1), width=dp(57), spacing=0)
        score_box.add_widget(Label(text=str(row["score"]), color=rgba(score_color), font_size="21sp", bold=True, halign="center", valign="bottom"))
        score_box.add_widget(Label(text="/100", color=rgba(MUTED), font_size="9sp", halign="center", valign="top"))
        card.add_widget(score_box)
        return card

    def export_results(self, *_):
        if not self.report:
            return
        try:
            output = os.path.join(self.user_data_dir, "deepscope_results.csv")
            export_csv(self.report, output)
            Clipboard.copy(report_to_csv(self.report))
            self._set_status("تم نسخ بيانات CSV كاملة إلى الحافظة، وحُفظت نسخة داخل مساحة التطبيق.", ACCENT)
        except Exception as exc:
            self._set_status("تعذر تصدير CSV: " + str(exc), RED)

    def _set_status(self, message, color):
        self.status_label.text = ar(message)
        self.status_label.color = rgba(color)


if __name__ == "__main__":
    DeepScopeApp().run()
