# -*- coding: utf-8 -*-

import os
import sys
import json
import base64
import mimetypes
import threading
import struct
from pathlib import Path
from tkinter import (
    Tk,
    Label,
    Button,
    Radiobutton,
    StringVar,
    IntVar,
    filedialog,
    messagebox,
    Scrollbar,
    Text,
    END,
    ttk,
    Toplevel,
)
from tkinterdnd2 import DND_FILES, TkinterDnD
from Crypto.Cipher import AES
from Crypto.Util.Padding import unpad
from io import BytesIO
from urllib import request
import F

try:
    from PIL import Image
except ImportError:
    Image = None


class NCMRC4:
    def __init__(self, key: bytes):
        self._key = key
        self._s_box = bytearray(range(256))
        self._key_box = bytearray(256)
        self._key_pos = 0

        j = 0
        for i in range(256):
            j = (j + self._s_box[i] + self._key[i % len(self._key)]) & 0xFF
            self._s_box[i], self._s_box[j] = self._s_box[j], self._s_box[i]

        for i in range(256):
            j = (i + 1) & 0xFF
            s_j = self._s_box[j]
            s_jj = self._s_box[(s_j + j) & 0xFF]
            self._key_box[i] = self._s_box[(s_jj + s_j) & 0xFF]

    def decrypt(self, ciphertext: bytes) -> bytes:
        plaintext = bytearray()
        for b in ciphertext:
            plaintext.append(b ^ self._key_box[self._key_pos])
            if self._key_pos >= 255:
                self._key_pos = 0
            else:
                self._key_pos += 1
        return bytes(plaintext)


class NCMAES:
    def __init__(self, key: bytes):
        assert len(key) == 16
        self._key = key
        self._cryptor = AES.new(self._key, AES.MODE_ECB)

    def decrypt(self, ciphertext: bytes) -> bytes:
        return self._cryptor.decrypt(ciphertext)

    def unpad(self, padded_data: bytes) -> bytes:
        return unpad(padded_data, len(self._key), "pkcs7")


class NCMDecoder:
    MAGIC_HEADER = b"CTENFDAM"
    AES_KEY_RC4_KEY = bytes.fromhex("687A4852416D736F356B496E62617857")
    RC4_KEY_XORBYTE = 0x64
    AES_KEY_METADATA = bytes.fromhex("2331346C6A6B5F215C5D2630553C2728")
    METADATA_XORBYTE = 0x63

    def __init__(self, ncm_path: str):
        self._path = Path(ncm_path)
        self._metadata = {}
        self._music_format = "mp3"
        self._cover_data = b""

    def _parse(self):
        with self._path.open("rb") as ncmfile:
            hdr = ncmfile.read(8)
            if hdr != self.MAGIC_HEADER:
                raise TypeError(f"{self._path} is not a valid ncm file.")

            ncmfile.read(2)
            rc4_key_enc_size = int.from_bytes(ncmfile.read(4), "little")
            rc4_key_enc = ncmfile.read(rc4_key_enc_size)
            metadata_enc_size = int.from_bytes(ncmfile.read(4), "little")
            metadata_enc = ncmfile.read(metadata_enc_size)
            ncmfile.read(9)
            cover_data_size = int.from_bytes(ncmfile.read(4), "little")
            cover_data = ncmfile.read(cover_data_size)
            music_data_enc = ncmfile.read()

        cryptor = NCMAES(self.AES_KEY_RC4_KEY)
        rc4_key = bytes(map(lambda b: b ^ self.RC4_KEY_XORBYTE, rc4_key_enc))
        rc4_key = cryptor.unpad(cryptor.decrypt(rc4_key))
        rc4_key = rc4_key[len(b"neteasecloudmusic") :]

        cryptor = NCMAES(self.AES_KEY_METADATA)
        metadata = bytes(map(lambda b: b ^ self.METADATA_XORBYTE, metadata_enc))
        metadata = base64.b64decode(metadata[len(b"163 key(Don't modify):") :])
        metadata = cryptor.unpad(cryptor.decrypt(metadata))

        metadata_type = metadata[: metadata.index(b":")].decode()
        metadata_json = metadata[metadata.index(b":") + 1 :]
        self._metadata = json.loads(metadata_json)

        if metadata_type == "dj":
            self._metadata = self._metadata.get("mainMusic", {})

        self._music_format = self._metadata.get("format", "mp3")
        self._cover_data = cover_data
        self._music_data_enc = music_data_enc
        self._rc4_key = rc4_key

    def _decrypt_music(self):
        cryptor = NCMRC4(self._rc4_key)
        return cryptor.decrypt(self._music_data_enc)

    def _get_cover_suffix(self):
        data = self._cover_data[:32]
        if data[:6] == b"\xff\xd8\xff":
            return ".jpg"
        elif data[:4] == b"\x89PNG":
            return ".png"
        elif data[:4] == b"GIF8":
            return ".gif"
        elif data[:2] == b"BM":
            return ".bmp"
        elif data[:4] == b"RIFF" and data[8:12] == b"WEBP":
            return ".webp"
        return ".jpg"

    def decrypt(self, output_path: str, output_format: str):
        self._parse()

        music_data = self._decrypt_music()

        output_path = Path(output_path)
        if output_format == "original":
            suffix = f".{self._music_format}"
        else:
            suffix = f".{output_format}"

        output_file = output_path.with_suffix(suffix)

        with open(output_file, "wb") as f:
            f.write(music_data)

        self._add_metadata(output_file, output_format)

        return output_file

    def _add_metadata(self, path: Path, output_format: str):
        try:
            if output_format == "original":
                format_to_use = self._music_format
            else:
                format_to_use = output_format

            if format_to_use == "flac":
                self._add_flac_metadata(path)
            elif format_to_use == "mp3":
                self._add_mp3_metadata(path)
        except Exception as e:
            print(f"Warning: Failed to add metadata: {e}")

    def _add_mp3_metadata(self, path: Path):
        from mutagen.mp3 import MP3
        from mutagen.id3 import ID3, TIT2, TALB, TPE1, TPE2, APIC, PictureType, Encoding

        audio = MP3(path)

        if audio.tags is None:
            audio.add_tags()

        audio["TIT2"] = TIT2(
            text=self._metadata.get("musicName", ""), encoding=Encoding.UTF8
        )
        audio["TALB"] = TALB(
            text=self._metadata.get("album", ""), encoding=Encoding.UTF8
        )

        artists = self._metadata.get("artist", [])
        artist_names = "/".join([a[0] for a in artists]) if artists else ""

        audio["TPE1"] = TPE1(text=artist_names, encoding=Encoding.UTF8)
        audio["TPE2"] = TPE2(text=artist_names, encoding=Encoding.UTF8)

        if self._cover_data:
            cover_suffix = self._get_cover_suffix()
            mime = mimetypes.types_map.get(cover_suffix, "image/jpeg")
            audio["APIC"] = APIC(
                type=PictureType.COVER_FRONT, mime=mime, data=self._cover_data
            )

        audio.save()

    def _add_flac_metadata(self, path: Path):
        from mutagen.flac import FLAC, Picture
        from mutagen.id3 import PictureType

        audio = FLAC(path)

        audio["title"] = self._metadata.get("musicName", "")
        audio["artist"] = [a[0] for a in self._metadata.get("artist", [])]
        audio["album"] = self._metadata.get("album", "")

        if self._cover_data:
            cover = Picture()
            cover.type = PictureType.COVER_FRONT
            cover.data = self._cover_data

            if Image:
                with BytesIO(self._cover_data) as data:
                    with Image.open(data) as f:
                        cover.mime = mimetypes.types_map.get(
                            self._get_cover_suffix(), "image/jpeg"
                        )
                        cover.width = f.width
                        cover.height = f.height
                        cover.depth = len(f.getbands()) * 8

            audio.add_picture(cover)

        audio.save()

    @property
    def music_name(self):
        return self._metadata.get("musicName", "Unknown")

    @property
    def music_format(self):
        return self._music_format


class NCMDecryptApp:
    def __init__(self):
        self.root = TkinterDnD.Tk()
        self.root.title("NCM解密工具")
        self.root.geometry("500x420")
        self.root.resizable(False, False)
        self.root.configure(bg="#f5f5f5")

        if not self._show_disclaimer():
            sys.exit(0)

        self.output_format = StringVar(value="original")
        self.file_list = []
        self.is_decrypting = False

        self._setup_style()
        self._create_ui()

    def _show_disclaimer(self):
        disclaimer_text = """本工具仅用于学习和研究目的。

请注意：
1. 解密受版权保护的音乐文件可能涉及法律问题
2. 请确保您有权解密这些文件
3. 解密后的文件请仅用于个人学习或备份
4. 未经授权传播解密后的音乐是违法行为
5. 本工具不承担任何法律责任

继续使用即表示您同意以上条款。"""

        dialog = Toplevel(self.root)
        dialog.title("免责声明")
        dialog.geometry("450x380")
        dialog.resizable(False, False)
        dialog.configure(bg="#f5f5f5")
        dialog.transient(self.root)
        dialog.grab_set()

        Label(
            dialog,
            text="使 用 须 知",
            font=("Microsoft YaHei", 14, "bold"),
            bg="#f5f5f5",
            fg="#cc0000",
        ).pack(pady=15)

        text_widget = Text(
            dialog,
            height=12,
            width=45,
            font=("Microsoft YaHei", 10),
            bg="#fffacd",
            relief="flat",
            state="disabled",
        )
        text_widget.pack(pady=10, padx=20)
        text_widget.config(state="normal")
        text_widget.insert(END, disclaimer_text)
        text_widget.config(state="disabled")

        btn_frame = Label(dialog, bg="#f5f5f5")
        btn_frame.pack(pady=15)

        result = [False]

        def on_agree():
            result[0] = True
            dialog.destroy()

        def on_disagree():
            result[0] = False
            dialog.destroy()

        Button(
            btn_frame,
            text="同 意 并 使 用",
            font=("Microsoft YaHei", 10, "bold"),
            width=18,
            height=2,
            bg="#4CAF50",
            fg="white",
            relief="flat",
            cursor="hand2",
            command=on_agree,
        ).pack(side="left", padx=10)

        Button(
            btn_frame,
            text="不 同 意",
            font=("Microsoft YaHei", 10),
            width=12,
            height=2,
            bg="#999999",
            fg="white",
            relief="flat",
            cursor="hand2",
            command=on_disagree,
        ).pack(side="left", padx=10)

        self.root.wait_window(dialog)
        return result[0]

    def _setup_style(self):
        style = ttk.Style()
        style.theme_use("clam")

        style.configure(
            "Title.TLabel",
            font=("Microsoft YaHei", 14, "bold"),
            background="#f5f5f5",
            foreground="#333333",
        )

        style.configure(
            "Info.TLabel",
            font=("Microsoft YaHei", 9),
            background="#f5f5f5",
            foreground="#666666",
        )

        style.configure(
            "Custom.TRadiobutton",
            font=("Microsoft YaHei", 9),
            background="#f5f5f5",
            foreground="#333333",
        )

        style.configure(
            "Drop.TLabel",
            font=("Microsoft YaHei", 10),
            background="#e8f4fc",
            foreground="#2c5aa0",
            relief="flat",
        )

    def _create_ui(self):
        title_label = ttk.Label(
            self.root,
            text="网易云音乐 NCM 解密",
            style="Title.TLabel",
        )
        title_label.pack(pady=(12, 5))

        count_label = ttk.Label(
            self.root,
            text="已选择 0 个文件",
            style="Info.TLabel",
        )
        count_label.pack(pady=(0, 8))
        self.count_label = count_label

        format_frame = ttk.Frame(self.root)
        format_frame.pack(pady=5)

        ttk.Label(format_frame, text="输出格式:", font=("Microsoft YaHei", 9)).pack(
            side="left", padx=5
        )

        for text, value in [
            ("保持原格式", "original"),
            ("MP3", "mp3"),
            ("FLAC", "flac"),
        ]:
            rb = ttk.Radiobutton(
                format_frame,
                text=text,
                variable=self.output_format,
                value=value,
                style="Custom.TRadiobutton",
            )
            rb.pack(side="left", padx=8)

        self.drop_label = Label(
            self.root,
            text="拖拽NCM文件到此处\n或点击下方按钮选择",
            font=("Microsoft YaHei", 10),
            bg="#e8f4fc",
            fg="#2c5aa0",
            width=40,
            height=5,
            relief="flat",
            cursor="hand2",
        )
        self.drop_label.pack(pady=8)
        self.drop_label.drop_target_register(DND_FILES)
        self.drop_label.dnd_bind("<<Drop>>", self._on_drop)
        self.drop_label.bind("<Button-1>", lambda e: self._select_files())

        btn_frame = ttk.Frame(self.root)
        btn_frame.pack(pady=8)

        btn_config = {"font": ("Microsoft YaHei", 9), "width": 12, "cursor": "hand2"}

        select_btn = Button(
            btn_frame,
            text="📁 选择文件",
            command=self._select_files,
            **btn_config,
        )
        select_btn.pack(side="left", padx=5)

        folder_btn = Button(
            btn_frame,
            text="📂 选择文件夹",
            command=self._select_folder,
            **btn_config,
        )
        folder_btn.pack(side="left", padx=5)

        clear_btn = Button(
            btn_frame,
            text="🗑️ 清空",
            command=self._clear_list,
            **btn_config,
        )
        clear_btn.pack(side="left", padx=5)

        settings_btn = Button(
            btn_frame,
            text="⚙️ 设置",
            command=self._open_settings,
            **btn_config,
        )
        settings_btn.pack(side="left", padx=5)

        action_frame = ttk.Frame(self.root)
        action_frame.pack(pady=5)

        self.decrypt_btn = Button(
            action_frame,
            text="🚀 开始解密",
            font=("Microsoft YaHei", 10, "bold"),
            command=self._start_decrypt,
            width=25,
            height=1,
            bg="#4CAF50",
            fg="white",
            cursor="hand2",
        )
        self.decrypt_btn.pack()

        self.progress = ttk.Progressbar(self.root, mode="determinate", length=450)
        self.progress.pack(pady=(8, 0))
        self.progress["value"] = 0

        log_frame = ttk.Frame(self.root)
        log_frame.pack(pady=8, fill="both", expand=True, padx=10)

        self.log_text = Text(
            log_frame,
            height=6,
            width=55,
            font=("Consolas", 9),
            state="disabled",
            bg="#ffffff",
            relief="flat",
            borderwidth=1,
        )
        self.log_text.pack(side="left", fill="both", expand=True)

        scrollbar = ttk.Scrollbar(log_frame, command=self.log_text.yview)
        scrollbar.pack(side="right", fill="y")
        self.log_text.config(yscrollcommand=scrollbar.set)

    def _log(self, message: str):
        self.log_text.config(state="normal")
        self.log_text.insert(END, message + "\n")
        self.log_text.see(END)
        self.log_text.config(state="disabled")

    def _update_count(self):
        self.count_label.config(text=f"已选择 {len(self.file_list)} 个文件")

    def _on_drop(self, event):
        files = self.root.tk.splitlist(event.data)
        added = 0
        for f in files:
            if f.lower().endswith(".ncm"):
                if f not in self.file_list:
                    self.file_list.append(f)
                    added += 1
                    self._log(f"已添加: {Path(f).name}")

        if added > 0:
            self._update_count()
            self._log(f"共 {len(self.file_list)} 个文件等待解密")

    def _select_files(self):
        files = filedialog.askopenfilenames(
            title="选择NCM文件", filetypes=[("NCM文件", "*.ncm")]
        )

        added = 0
        for f in files:
            if f not in self.file_list:
                self.file_list.append(f)
                added += 1
                self._log(f"已添加: {Path(f).name}")

        if added > 0:
            self._update_count()
            self._log(f"共 {len(self.file_list)} 个文件等待解密")

    def _select_folder(self):
        folder = filedialog.askdirectory(title="选择包含NCM文件的文件夹")
        if folder:
            ncm_files = list(Path(folder).glob("*.ncm")) + list(
                Path(folder).glob("**/*.ncm")
            )
            added = 0
            for f in ncm_files:
                f_str = str(f)
                if f_str not in self.file_list:
                    self.file_list.append(f_str)
                    added += 1
                    self._log(f"已添加: {f.name}")

            if added > 0:
                self._update_count()
                self._log(
                    f"从文件夹添加了 {added} 个文件，共 {len(self.file_list)} 个等待解密"
                )
            else:
                self._log("文件夹中没有找到NCM文件")

    def _clear_list(self):
        self.file_list = []
        self._update_count()
        self._log("列表已清空")

    def _open_settings(self):
        F.SettingsWindow(self.root).show()

    def _start_decrypt(self):
        if not self.file_list:
            messagebox.showerror("警告", "请先添加NCM文件")
            return

        if self.is_decrypting:
            return

        output_dir = filedialog.askdirectory(title="选择输出目录")

        if not output_dir:
            return

        self.is_decrypting = True
        self.decrypt_btn.config(state="disabled", text="解密中...")
        self.progress["maximum"] = len(self.file_list)
        self.progress["value"] = 0

        thread = threading.Thread(
            target=self._decrypt_worker, args=(output_dir,), daemon=True
        )
        thread.start()

    def _decrypt_worker(self, output_dir):
        format_choice = self.output_format.get()
        success_count = 0
        fail_count = 0

        for i, ncm_file in enumerate(self.file_list):
            try:
                self._log(f"正在解密: {Path(ncm_file).name}")

                decoder = NCMDecoder(ncm_file)
                output_path = Path(output_dir) / Path(ncm_file).stem
                result = decoder.decrypt(str(output_path), format_choice)

                self._log(f"✓ {result.name}")
                success_count += 1

            except Exception as e:
                self._log(f"✗ {Path(ncm_file).name} - {str(e)}")
                fail_count += 1

            self.progress["value"] = i + 1
            self.root.update_idletasks()

        self.root.after(0, self._decrypt_complete, success_count, fail_count)

    def _decrypt_complete(self, success, fail):
        self.is_decrypting = False
        self.decrypt_btn.config(state="normal", text="🚀 开始解密")
        self._log(f"完成: 成功 {success} 个, 失败 {fail} 个")
        self.file_list = []
        self._update_count()
        self.progress["value"] = 0

        messagebox.showinfo("完成", f"解密完成!\n成功: {success}\n失败: {fail}")

    def run(self):
        self.root.mainloop()


def main():
    if len(sys.argv) >= 3 and sys.argv[1] == "--decrypt":
        ncm_file = sys.argv[2]
        from pathlib import Path

        root = Tk()
        root.withdraw()

        if not ncm_file.lower().endswith(".ncm"):
            messagebox.showerror("错误", "请选择NCM格式的文件！")
            return

        try:
            decoder = NCMDecoder(ncm_file)
            output_path = Path(ncm_file).parent / Path(ncm_file).stem
            result = decoder.decrypt(str(output_path), "mp3")
            messagebox.showinfo("成功", f"解密成功！\n文件已保存为: {result.name}")
        except Exception as e:
            messagebox.showerror("解密失败", f"文件解密失败: {str(e)}")
        return

    try:
        app = NCMDecryptApp()
        app.run()
    except Exception as e:
        print(f"Error: {e}")
        messagebox.showerror("错误", f"程序启动失败: {str(e)}")


if __name__ == "__main__":
    main()
