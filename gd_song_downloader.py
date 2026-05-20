import requests
import re
import os
import sys
from tkinter import *
from tkinter import ttk
from tkinter import filedialog, messagebox
import threading
import time
import json

def resource_path(relative_path):
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)

def download_song_thread():
    thread = threading.Thread(target=download_song)
    thread.daemon = True
    thread.start()

def update_progress(percent, text=""):
    progress_bar['value'] = percent
    progress_label.config(text=f"{percent:.1f}%")
    if text:
        status_label.config(text=text)
    root.update_idletasks()

def download_song():
    song_id = entry_id.get().strip()
    if not song_id:
        messagebox.showwarning("Ошибка", "Введите ID песни")
        return
    
    if not folder_path.get():
        messagebox.showwarning("Ошибка", "Выберите папку для сохранения")
        return
    
    # Блокируем кнопку
    download_btn.config(state=DISABLED, text="⏳ СКАЧИВАНИЕ...")
    update_progress(0, f"Поиск песни ID {song_id}...")
    
    def download():
        # СОЗДАЁМ ВСЁ ЗАНОВО ДЛЯ КАЖДОГО СКАЧИВАНИЯ
        session = None
        try:
            # 1. Создаём НОВУЮ сессию
            session = requests.Session()
            
            # 2. Свежие заголовки
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "en-US,en;q=0.5",
                "Accept-Encoding": "gzip, deflate, br",
                "Connection": "keep-alive",
                "Upgrade-Insecure-Requests": "1",
                "Cache-Control": "no-cache",  # Не кешировать
                "Pragma": "no-cache"
            }
            
            # 3. Получаем страницу
            listen_url = f"https://www.newgrounds.com/audio/listen/{song_id}"
            update_progress(5, f"Загрузка страницы...")
            
            response = session.get(listen_url, headers=headers, timeout=15)
            
            if response.status_code == 404:
                update_progress(0, "❌ Песня не найдена")
                messagebox.showerror("Ошибка", f"Песня с ID {song_id} не найдена")
                return
            
            update_progress(15, "Поиск ссылки на аудио...")
            
            # 4. Ищем ссылку (свежий поиск)
            audio_url = None
            file_ext = None
            
            # Поиск в JSON
            json_patterns = [
                r'{"url":"([^"]+\.(?:ogg|mp3)[^"]*)"',
                r'"audioUrl":"([^"]+\.(?:ogg|mp3)[^"]*)"',
                r'"url":"([^"]+\.(?:ogg|mp3)[^"]*)"',
                r'audio_url:\s*"([^"]+\.(?:ogg|mp3))"'
            ]
            
            for pattern in json_patterns:
                match = re.search(pattern, response.text)
                if match:
                    audio_url = match.group(1).replace("\\/", "/")
                    if audio_url.startswith("//"):
                        audio_url = "https:" + audio_url
                    file_ext = "ogg" if ".ogg" in audio_url else "mp3"
                    break
            
            # Поиск в HTML
            if not audio_url:
                html_patterns = [
                    r'<source[^>]+src="([^"]+\.(?:ogg|mp3))"',
                    r'data-file="([^"]+\.(?:ogg|mp3))"',
                    r'href="([^"]+\.(?:ogg|mp3))"',
                    r'https?://[^\s"\']+\.(?:ogg|mp3)'
                ]
                
                for pattern in html_patterns:
                    matches = re.findall(pattern, response.text, re.IGNORECASE)
                    for match in matches:
                        url = match
                        if url.startswith("//"):
                            url = "https:" + url
                        if ".ogg" in url.lower():
                            audio_url = url
                            file_ext = "ogg"
                            break
                        elif ".mp3" in url.lower():
                            audio_url = url
                            file_ext = "mp3"
                            break
                    if audio_url:
                        break
            
            if not audio_url:
                update_progress(0, "❌ Не найдена ссылка")
                messagebox.showerror("Ошибка", f"Не удалось найти ссылку на аудио")
                return
            
            # 5. Скачиваем с НОВЫМИ заголовками
            update_progress(25, f"Скачивание {file_ext.upper()}...")
            
            headers_download = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                "Accept": "*/*",
                "Accept-Language": "en-US,en;q=0.5",
                "Referer": listen_url,
                "Connection": "keep-alive",
            }
            
            # НОВЫЙ запрос на скачивание
            dl_response = session.get(audio_url, headers=headers_download, stream=True, timeout=30)
            dl_response.raise_for_status()
            
            save_path = os.path.join(folder_path.get(), f"{song_id}.{file_ext}")
            
            downloaded = 0
            start_time = time.time()
            
            with open(save_path, "wb") as f:
                for chunk in dl_response.iter_content(chunk_size=131072):
                    if chunk:
                        f.write(chunk)
                        downloaded += len(chunk)
                        
                        elapsed = time.time() - start_time
                        if elapsed > 0 and downloaded > 0:
                            speed = downloaded / elapsed / 1024
                            # Прогресс от 25% до 95%
                            percent = min(95, 25 + min(elapsed, 30) / 30 * 70)
                            update_progress(percent, f"{speed:.0f} KB/s | {downloaded//1024} KB")
            
            update_progress(100, f"✅ Готово! {song_id}.{file_ext}")
            
            file_size = os.path.getsize(save_path) // 1024
            messagebox.showinfo("Успех", f"Песня {song_id}.{file_ext} скачана!\nРазмер: {file_size} KB")
            
        except requests.exceptions.RequestException as e:
            update_progress(0, "❌ Ошибка сети")
            messagebox.showerror("Ошибка", f"Ошибка соединения:\n{str(e)[:200]}")
        except Exception as e:
            update_progress(0, "❌ Ошибка")
            messagebox.showerror("Ошибка", str(e))
        finally:
            # 6. ВАЖНО: Закрываем сессию
            if session:
                session.close()
                session = None
            
            # 7. Небольшая задержка перед разблокировкой
            time.sleep(0.5)
            
            # 8. Разблокируем кнопку
            download_btn.config(state=NORMAL, text="⬇ СКАЧАТЬ ПЕСНЮ")
    
    # Запускаем в отдельном потоке
    thread = threading.Thread(target=download)
    thread.daemon = True
    thread.start()

def select_folder():
    folder = filedialog.askdirectory(title="Выбери папку Geometry Dash (Resources)")
    if folder:
        folder_path.set(folder)
        folder_label.config(text=folder)
        
        folder_name = os.path.basename(folder)
        if folder_name.lower() == "resources":
            status_label.config(text="✅ Отлично! Это правильная папка Resources")
        else:
            status_label.config(text="ℹ️ Убедись, что выбрана папка Resources")

def show_help():
    messagebox.showinfo("Подсказка по папкам", 
        "📁 КУДА СОХРАНЯТЬ ПЕСНИ ДЛЯ GEOMETRY DASH:\n\n"
        "1. Открой папку с Geometry Dash\n"
        "2. Найди папку Resources\n"
        "3. Путь: ...\\Geometry Dash\\Resources\n"
        "4. Сохраняй песни туда\n"
        "5. Файлы: ID.ogg или ID.mp3\n\n"
        "🎮 После скачивания перезапусти Geometry Dash")

def check_song():
    song_id = entry_id.get().strip()
    if not song_id:
        return
    
    status_label.config(text=f"Проверка ID {song_id}...")
    root.update()
    
    def check():
        session = None
        try:
            session = requests.Session()
            url = f"https://www.newgrounds.com/audio/listen/{song_id}"
            response = session.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=10)
            
            if response.status_code == 200:
                if "doesn't exist" in response.text.lower():
                    root.after(0, lambda: status_label.config(text=f"❌ Песня {song_id} не найдена"))
                else:
                    root.after(0, lambda: status_label.config(text=f"✅ Песня {song_id} существует!"))
                    root.after(0, lambda: messagebox.showinfo("Существует", f"Песня с ID {song_id} найдена!"))
            else:
                root.after(0, lambda: status_label.config(text=f"❌ Песня {song_id} не найдена"))
        except Exception as e:
            root.after(0, lambda: status_label.config(text=f"Ошибка: {e}"))
        finally:
            if session:
                session.close()
    
    thread = threading.Thread(target=check)
    thread.daemon = True
    thread.start()

# Создаём окно
root = Tk()
root.title("GD Song Downloader — Newgrounds")
root.geometry("680x460")
root.resizable(False, False)

try:
    root.iconbitmap(resource_path("gd_icon.ico"))
except:
    pass

folder_path = StringVar()

# Интерфейс
Label(root, text="ID песни (цифры из URL Newgrounds):", font=("Arial", 10)).pack(pady=(15,0))

frame_id = Frame(root)
frame_id.pack(pady=5)

entry_id = Entry(frame_id, font=("Arial", 14), width=20, justify="center")
entry_id.pack(side=LEFT, padx=(0,10))
entry_id.insert(0, "1568431")

check_btn = Button(frame_id, text="🔍 Проверить ID", command=check_song, 
                   bg="blue", fg="white", font=("Arial", 9))
check_btn.pack(side=LEFT)

Label(root, text="Папка для сохранения (Resources):", font=("Arial", 10)).pack(pady=(10,0))
frame_folder = Frame(root)
frame_folder.pack(pady=5)

folder_label = Label(frame_folder, text="Не выбрана", fg="gray", width=45, anchor="w", font=("Arial", 9))
folder_label.pack(side=LEFT, padx=(0,10))

Button(frame_folder, text="Выбрать папку", command=select_folder).pack(side=LEFT)

help_btn = Button(root, text="❓ Куда сохранять?", command=show_help, 
                  bg="orange", fg="white", font=("Arial", 9), padx=10)
help_btn.pack(pady=(5,0))

# Прогресс-бар
progress_frame = LabelFrame(root, text="Прогресс скачивания", padx=10, pady=5)
progress_frame.pack(fill="x", padx=20, pady=10)

progress_bar = ttk.Progressbar(progress_frame, length=400, mode='determinate', maximum=100)
progress_bar.pack(pady=5)

progress_label = Label(progress_frame, text="0%", font=("Arial", 9))
progress_label.pack()

download_btn = Button(root, text="⬇ СКАЧАТЬ ПЕСНЮ", command=download_song_thread, 
                      bg="green", fg="white", font=("Arial", 12, "bold"), padx=20, pady=5)
download_btn.pack(pady=10)

status_label = Label(root, text="Готов | Можно скачивать много песен подряд", 
                     relief=SUNKEN, anchor=W, font=("Arial", 9), fg="blue")
status_label.pack(side=BOTTOM, fill=X)

root.mainloop()
