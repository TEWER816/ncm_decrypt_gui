# -*- coding: utf-8 -*-

import os
import sys
import json
import base64
import mimetypes
import struct
import subprocess
from pathlib import Path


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
        from Crypto.Cipher import AES
        from Crypto.Util.Padding import unpad

        assert len(key) == 16
        self._key = key
        self._cryptor = AES.new(self._key, AES.MODE_ECB)

    def decrypt(self, ciphertext: bytes) -> bytes:
        return self._cryptor.decrypt(ciphertext)

    def unpad(self, padded_data: bytes) -> bytes:
        from Crypto.Util.Padding import unpad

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

    def decrypt(self, output_path: str, output_format: str = "mp3"):
        self._parse()

        music_data = self._decrypt_music()

        output_path = Path(output_path)
        suffix = f".{output_format}"

        output_file = output_path.with_suffix(suffix)

        with open(output_file, "wb") as f:
            f.write(music_data)

        self._add_metadata(output_file, output_format)

        return output_file

    def _add_metadata(self, path: Path, output_format: str):
        try:
            if output_format == "flac":
                self._add_flac_metadata(path)
            elif output_format == "mp3":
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
            cover.mime = mimetypes.types_map.get(self._get_cover_suffix(), "image/jpeg")
            audio.add_picture(cover)

        audio.save()

    @property
    def music_name(self):
        return self._metadata.get("musicName", "Unknown")

    @property
    def music_format(self):
        return self._music_format


def quick_decrypt(ncm_file_path):
    try:
        ncm_path = Path(ncm_file_path)
        if not ncm_path.exists():
            print(f"文件不存在: {ncm_file_path}")
            return False

        if not ncm_path.suffix.lower() == ".ncm":
            print(f"不是NCM文件: {ncm_file_path}")
            return False

        decoder = NCMDecoder(str(ncm_path))
        output_path = ncm_path.parent / ncm_path.stem

        result = decoder.decrypt(str(output_path), "mp3")

        print(f"解密成功: {result}")
        return True

    except Exception as e:
        print(f"解密失败: {str(e)}")
        return False


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("用法: quick_decrypt.py <ncm文件路径>")
        input("按回车键退出...")
        sys.exit(1)

    ncm_file = sys.argv[1]
    success = quick_decrypt(ncm_file)

    if not success:
        input("按回车键退出...")
        sys.exit(1)
