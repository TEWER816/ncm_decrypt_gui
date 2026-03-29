# -*- coding: utf-8 -*-

import os
import sys
import json
import base64
import mimetypes
import struct
import winreg
from pathlib import Path
from tkinter import (
    Tk,
    Toplevel,
    Label,
    Button,
    Checkbutton,
    IntVar,
    messagebox,
    filedialog,
)
import threading


class NCMSettings:
    def __init__(self, config_file="ncm_config.json"):
        self.config_file = config_file
        self.config = self._load_config()

    def _load_config(self):
        if os.path.exists(self.config_file):
            try:
                with open(self.config_file, "r", encoding="utf-8") as f:
                    return json.load(f)
            except:
                pass
        return {"right_menu_enabled": False, "default_format": "mp3"}

    def _save_config(self):
        with open(self.config_file, "w", encoding="utf-8") as f:
            json.dump(self.config, f, ensure_ascii=False, indent=2)

    def get(self, key, default=None):
        return self.config.get(key, default)

    def set(self, key, value):
        self.config[key] = value
        self._save_config()

    def is_right_menu_enabled(self):
        return self.config.get("right_menu_enabled", False)

    def enable_right_menu(self):
        self._register_context_menu()
        self.config["right_menu_enabled"] = True
        self._save_config()

    def disable_right_menu(self):
        self._unregister_context_menu()
        self.config["right_menu_enabled"] = False
        self._save_config()

    def _get_base_dir(self):
        if getattr(sys, "frozen", False):
            return os.path.dirname(sys.executable)
        else:
            return os.path.dirname(os.path.abspath(__file__))

    def _register_context_menu(self):
        try:
            exe_path = sys.executable
            base_dir = self._get_base_dir()
            script_path = os.path.join(base_dir, "quick_decrypt.py")

            if getattr(sys, "frozen", False):
                decrypt_cmd = f'"{exe_path}" --decrypt "%1"'
            else:
                decrypt_cmd = f'"{sys.executable}" "{script_path}" "%1"'

            key_path = r"Software\Classes\*\shell\NCMDecrypt"
            key = winreg.CreateKey(winreg.HKEY_CURRENT_USER, key_path)
            winreg.SetValueEx(key, "", 0, winreg.REG_SZ, "NCM一键解密")
            winreg.SetValueEx(key, "Icon", 0, winreg.REG_SZ, exe_path)
            winreg.CloseKey(key)

            key_path = r"Software\Classes\*\shell\NCMDecrypt\command"
            key = winreg.CreateKey(winreg.HKEY_CURRENT_USER, key_path)
            winreg.SetValueEx(key, "", 0, winreg.REG_SZ, decrypt_cmd)
            winreg.CloseKey(key)

            ncm_key_path = r"Software\Classes\.ncm\shell\NCMDecrypt"
            ncm_key = winreg.CreateKey(winreg.HKEY_CURRENT_USER, ncm_key_path)
            winreg.SetValueEx(ncm_key, "", 0, winreg.REG_SZ, "NCM一键解密")
            winreg.SetValueEx(ncm_key, "Icon", 0, winreg.REG_SZ, exe_path)
            winreg.CloseKey(ncm_key)

            ncm_key_path = r"Software\Classes\.ncm\shell\NCMDecrypt\command"
            ncm_key = winreg.CreateKey(winreg.HKEY_CURRENT_USER, ncm_key_path)
            winreg.SetValueEx(ncm_key, "", 0, winreg.REG_SZ, decrypt_cmd)
            winreg.CloseKey(ncm_key)

        except Exception as e:
            raise Exception(f"注册右键菜单失败: {str(e)}")

    def _unregister_context_menu(self):
        try:
            keys_to_delete = [
                r"Software\Classes\*\shell\NCMDecrypt",
                r"Software\Classes\.ncm\shell\NCMDecrypt",
            ]
            for key_path in keys_to_delete:
                try:
                    winreg.DeleteKey(winreg.HKEY_CURRENT_USER, key_path)
                except:
                    pass
        except Exception as e:
            raise Exception(f"取消注册右键菜单失败: {str(e)}")


class SettingsWindow:
    def __init__(self, parent=None):
        self.settings = NCMSettings()
        self.window = Toplevel(parent) if parent else Tk()
        self.window.title("NCM解密工具 - 设置")
        self.window.geometry("400x320")
        self.window.resizable(False, False)
        self.window.configure(bg="#f5f5f5")

        if parent:
            self.window.transient(parent)
            self.window.grab_set()

        self._create_ui()

    def _create_ui(self):
        title = Label(
            self.window,
            text="高级设置",
            font=("Microsoft YaHei", 14, "bold"),
            bg="#f5f5f5",
            fg="#333",
        )
        title.pack(pady=15)

        menu_frame = Label(self.window, bg="#f5f5f5")
        menu_frame.pack(pady=10, fill="x", padx=30)

        self.menu_var = IntVar(value=1 if self.settings.is_right_menu_enabled() else 0)

        menu_check = Checkbutton(
            menu_frame,
            text="启用右键菜单集成",
            variable=self.menu_var,
            font=("Microsoft YaHei", 10),
            bg="#f5f5f5",
            activebackground="#f5f5f5",
            command=self._on_menu_toggle,
        )
        menu_check.pack(anchor="w")

        menu_desc = Label(
            menu_frame,
            text='启用后，右键点击NCM文件时会出现\n"NCM一键解密"选项',
            font=("Microsoft YaHei", 8),
            fg="#666",
            bg="#f5f5f5",
            justify="left",
        )
        menu_desc.pack(anchor="w", pady=(5, 15))

        btn_frame = Label(self.window, bg="#f5f5f5")
        btn_frame.pack(pady=10)

        self.status_label = Label(
            btn_frame,
            text="",
            font=("Microsoft YaHei", 9),
            bg="#f5f5f5",
            fg="#666",
        )
        self.status_label.pack(pady=10)

        close_btn = Button(
            self.window,
            text="关 闭",
            font=("Microsoft YaHei", 10, "bold"),
            width=20,
            height=2,
            bg="#666666",
            fg="white",
            relief="flat",
            cursor="hand2",
            command=self.window.destroy,
        )
        close_btn.pack(pady=20)

        close_btn.bind("<Enter>", lambda e: close_btn.config(bg="#888888"))
        close_btn.bind("<Leave>", lambda e: close_btn.config(bg="#666666"))

        self._update_status()

    def _on_menu_toggle(self):
        try:
            if self.menu_var.get() == 1:
                self.settings.enable_right_menu()
                messagebox.showinfo("成功", "右键菜单已启用！\n右键点击NCM文件试试")
            else:
                self.settings.disable_right_menu()
                messagebox.showinfo("成功", "右键菜单已禁用")
            self._update_status()
        except Exception as e:
            messagebox.showerror("错误", str(e))
            self.menu_var.set(1 if self.settings.is_right_menu_enabled() else 0)

    def _update_status(self):
        if self.settings.is_right_menu_enabled():
            self.status_label.config(text="✓ 右键菜单已启用", fg="#4CAF50")
        else:
            self.status_label.config(text="✗ 右键菜单未启用", fg="#999")

    def show(self):
        self.window.mainloop()


def main():
    SettingsWindow().show()


if __name__ == "__main__":
    main()
