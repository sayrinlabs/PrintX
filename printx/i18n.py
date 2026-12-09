# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Sayrin Labs - info@sayrin.com
"""Tiny gettext-like translation: source strings are English, TR holds Turkish translations.
Add a language by adding a dict to LANGS (contributions welcome)."""
from __future__ import annotations

import locale
import os

LANGS: dict = {"tr": {
    "File": "Dosya", "Edit": "Düzenle", "Label": "Etiket", "Printer": "Yazıcı", "Help": "Yardım",
    "New": "Yeni", "Open…": "Aç…", "Save": "Kaydet", "Save as…": "Farklı kaydet…",
    "Export PNG…": "PNG olarak kaydet…", "Quit": "Çıkış", "Undo": "Geri al", "Redo": "Yinele",
    "Delete": "Sil", "Duplicate": "Çoğalt", "Print…": "Yazdır…", "Data…": "Veri…",
    "Scan for printers": "Yazıcıları tara", "About": "Hakkında", "Zoom in": "Yakınlaştır",
    "Zoom out": "Uzaklaştır", "Fit": "Sığdır", "Text": "Yazı", "QR code": "QR kod", "Barcode": "Barkod",
    "Image": "Resim", "Rectangle": "Kutu", "Line": "Çizgi", "Add": "Ekle",
    "Printers": "Yazıcılar", "Properties": "Özellikler", "Scan": "Tara", "Scanning…": "Taranıyor…",
    "Connect": "Bağlan", "Disconnect": "Bağlantıyı kes", "Refresh": "Yenile",
    "No printers found. Switch the printer on, close other apps that use it, and scan again.":
        "Yazıcı bulunamadı. Yazıcıyı aç, onu kullanan diğer uygulamaları kapat ve tekrar tara.",
    "Not connected": "Bağlı değil", "Connected": "Bağlı", "Connecting…": "Bağlanıyor…",
    "Battery": "Pil", "unknown": "bilinmiyor", "experimental": "deneysel",
    "Position and size (mm)": "Konum ve boyut (mm)", "Rotation": "Döndürme", "Size (pt)": "Boyut (pt)",
    "Font": "Yazı tipi", "Bold": "Kalın", "Italic": "İtalik", "Align": "Hizala", "Left": "Sol",
    "Center": "Orta", "Right": "Sağ", "Vertical": "Dikey", "Top": "Üst", "Middle": "Orta",
    "Bottom": "Alt", "Shrink to fit": "Sığacak şekilde küçült", "White on black": "Siyah zemin, beyaz yazı",
    "Content": "İçerik", "Type": "Tür", "Show text": "Yazıyı göster", "Error correction": "Hata düzeltme",
    "Choose image…": "Resim seç…", "Dither": "Titreşim (gri tonlar)", "Line thickness (mm)": "Çizgi kalınlığı (mm)",
    "Filled": "Dolu", "Name": "Ad", "Size preset": "Hazır boyut", "Width (mm)": "Genişlik (mm)",
    "Height (mm)": "Yükseklik (mm)", "Custom": "Özel", "Use {{name}} in texts to insert data from a table.":
        "Tablodan veri eklemek için yazılarda {{ad}} kullan.",
    "Printer to use": "Kullanılacak yazıcı", "Copies": "Adet", "Darkness": "Koyuluk",
    "Rotate 180°": "180° çevir", "What to print": "Ne basılsın", "This label": "Bu etiket",
    "All data rows": "Tüm veri satırları", "All imported labels": "İçe aktarılan tüm etiketler",
    "Print": "Yazdır", "Cancel": "İptal", "Close": "Kapat", "Printing…": "Basılıyor…", "Done": "Tamam",
    "Printed.": "Basıldı.", "Error": "Hata", "No printer connected. Connect a printer in the Printers panel.":
        "Bağlı yazıcı yok. Yazıcılar panelinden bir yazıcıya bağlan.",
    "Add row": "Satır ekle", "Remove row": "Satırı sil", "Import CSV…": "CSV içe aktar…",
    "Data for batch printing": "Toplu baskı verisi", "No variables yet": "Henüz değişken yok",
    "Unsaved changes": "Kaydedilmemiş değişiklikler", "Save changes before closing?": "Kapatmadan önce kaydedilsin mi?",
    "Label files (*.printx *.json)": "Etiket dosyaları (*.printx *.json)", "Images (*.png *.jpg *.jpeg *.bmp)":
        "Resimler (*.png *.jpg *.jpeg *.bmp)", "Label size was set to the printer's resolution: {dpi} dpi":
        "Etiket çözünürlüğü yazıcıya göre ayarlandı: {dpi} dpi", "Preview": "Önizleme",
    "label(s)": "etiket", "Untitled": "Adsız", "Drivers loaded": "Yüklü sürücüler",
    "Open-source label editor and printer manager.": "Açık kaynak etiket editörü ve yazıcı yöneticisi.",
    "Experimental driver: not verified on real hardware.": "Deneysel sürücü: gerçek cihazda doğrulanmadı.",
    "Label is wider than the print head of this printer.": "Etiket bu yazıcının baskı kafasından geniş.",
    "Pages": "Sayfa", "Editor": "Editör", "Load drivers from the drivers folder": "Sürücü klasöründeki sürücüleri yükle",
    "Driver files are Python code. Only enable this for drivers you trust.":
        "Sürücü dosyaları Python kodudur. Yalnızca güvendiğin sürücüler için aç.",
    "Restart PrintX to apply this change.": "Bu değişiklik için PrintX'i yeniden başlat.", "Align": "Hizala", "Align left": "Sola hizala", "Center horizontally": "Yatay ortala",
    "Align right": "Sağa hizala", "Align top": "Üste hizala", "Center vertically": "Dikey ortala",
    "Align bottom": "Alta hizala", "Distribute horizontally": "Yatay eşit dağıt",
    "Distribute vertically": "Dikey eşit dağıt", "Guides": "Kılavuz", "Grid": "Izgara", "Show grid": "Izgarayı göster",
    "Clear guides": "Kılavuzları sil", "selected": "öğe seçili", "Select an element first.": "Önce bir öğe seç.",
    "Select at least three elements to distribute them.": "Eşit dağıtmak için en az üç öğe seç.",
    "Snap to edges, centres and guides (hold Alt to disable)": "Kenar, orta ve kılavuzlara yapış (Alt basılıyken kapalı)",
    "Drag from a ruler to add a guide; drag it back to remove it":
        "Cetvelden sürükleyerek kılavuz ekle; geri sürükleyerek sil", "Data": "Veri", "Virtual printer (PNG files)": "Sanal yazıcı (PNG dosyaları)", "Settings": "Ayarlar", "Label editor": "Etiket editörü",
    "Drag, resize and print · single or batch": "Sürükle, boyutlandır ve bas · tek ya da toplu",
    "Bluetooth printers · live battery level": "Bluetooth yazıcılar · canlı pil seviyesi",
    "Language": "Dil", "Theme": "Tema", "Dark": "Koyu", "Light": "Açık", "Light theme": "Açık tema",
    "Dark theme": "Koyu tema", "Connect to the last printer automatically": "Son yazıcıya otomatik bağlan",
    "Open driver folder": "Sürücü klasörünü aç", "Drivers": "Sürücüler",
    "Restart PrintX to apply the new language.": "Yeni dil için PrintX'i yeniden başlat.", "Select an element to edit it.": "Düzenlemek için bir öğe seç.",
}}


def detect() -> str:
    env = os.environ.get("PRINTX_LANG")
    if env:
        return env.lower()[:2]
    try:
        return (locale.getlocale()[0] or locale.getdefaultlocale()[0] or "en")[:2].lower()
    except Exception:
        return "en"


_current = detect()


def set_language(code: str) -> None:
    global _current
    _current = code.lower()[:2]


def _(text: str) -> str:
    return LANGS.get(_current, {}).get(text, text)

LANGS["tr"].update({
    "System printer": "Sistem yazıcısı",
    "Lets every program on this computer (Word, PDF readers, Excel, browsers) print to PrintX. PrintX must be running.":
        "Bu bilgisayardaki her programın (Word, PDF okuyucu, Excel, tarayıcı) PrintX'e yazdırmasını sağlar. "
        "PrintX açık olmalı.",
    "Enable the system printer": "Sistem yazıcısını aç",
    "Open in the editor": "Editörde aç",
    "Print directly": "Doğrudan yazdır",
    "Incoming pages": "Gelen sayfalar",
    "Address": "Adres",
    "Add to this computer": "Bu bilgisayara ekle",
    "If adding fails, add it by hand: Settings > Printers & scanners > Add device > Add manually > "
    "Select a shared printer by name > paste the address above.":
        "Eklenemezse elle ekle: Ayarlar > Yazıcılar ve tarayıcılar > Cihaz ekle > El ile ekle > "
        "Ad ile paylaşılan bir yazıcı seç > yukarıdaki adresi yapıştır.",
    "System printer could not start: ": "Sistem yazıcısı başlatılamadı: ",
    "Adding the printer…": "Yazıcı ekleniyor…",
    "The Sayrin PrintX printer was added.": "Sayrin PrintX yazıcısı eklendi.",
    "The printer could not be added automatically. Please add it by hand (steps below the button).":
        "Yazıcı otomatik eklenemedi. Lütfen elle ekle (adımlar butonun altında).",
    "No printer connected - the pages were opened in the editor.": "Bağlı yazıcı yok - sayfalar editörde açıldı.",
})
LANGS["tr"].update({
    "The page looks cut off at the edge: the paper size chosen in the other program does not match its label. "
    "Choose the same size and orientation there (for example 40 x 12 mm landscape).":
        "Sayfa kenardan kesilmiş görünüyor: diğer programda seçilen kâğıt boyutu etiketle uyuşmuyor. "
        "Orada aynı boyutu ve yönü seç (örneğin 40 x 12 mm yatay).",
})
