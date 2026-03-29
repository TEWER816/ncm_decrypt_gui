# NCM解密工具

![Python](https://img.shields.io/badge/Python-3.11+-blue.svg)
![Platform](https://img.shields.io/badge/Platform-Windows-lightgrey.svg)
![License](https://img.shields.io/badge/License-MIT-green.svg)

网易云音乐 NCM 格式解密工具，支持批量解密、右键菜单集成等功能。

## 功能特点

- 🎵 **批量解密** - 支持同时解密多个NCM文件
- 📁 **文件夹导入** - 一键导入文件夹内所有NCM文件
- 🖱️ **右键菜单** - 启用后可在文件管理器中右键一键解密
- 🎨 **保留封面** - 自动保留并嵌入歌曲封面
- 📝 **保留元数据** - 自动保留歌曲名称、歌手、专辑等信息
- 🖥️ **跨平台支持** - 同时支持Python环境和Windows exe

## 环境要求

### Python环境（开发/运行）

- Python 3.11 或更高版本
- Windows 10/11

### 安装依赖

```bash
pip install -r requirements.txt
```

### 依赖列表

```
pycryptodome    # AES/RC4加密解密
mutagen         # 音乐元数据处理
Pillow          # 图片处理
tkinterdnd2     # 拖拽功能支持
```

## 使用方法

### 1. Python环境运行

```bash
python ncm_decrypt_gui.py
```

### 2. Windows exe运行

下载 `NCMDecrypt.exe` 直接运行。

## 界面功能

### 主界面

1. **添加文件** - 点击"选择文件"或"选择文件夹"添加NCM文件
2. **拖拽添加** - 将NCM文件拖拽到窗口中
3. **输出格式** - 选择保持原格式、转换为MP3或FLAC
4. **开始解密** - 选择输出目录后开始解密
5. **设置** - 打开高级设置

### 设置功能

点击"⚙️ 设置"按钮可打开设置界面：

- **右键菜单集成** - 启用后在Windows文件管理器中右键点击任意文件都会出现"NCM一键解密"选项

## 右键菜单使用

1. 运行程序，点击"⚙️ 设置"
2. 勾选"启用右键菜单集成"
3. 在文件管理器中右键点击NCM文件
4. 选择"NCM一键解密"
5. 文件会自动解密到同级目录（MP3格式）

## 文件说明

```
ncm/                      # 项目根目录
├── ncm_decrypt_gui.py   # 主程序（GUI界面）
├── F.py                 # 设置界面模块
├── quick_decrypt.py     # 右键菜单调用脚本
├── requirements.txt     # Python依赖
├── README.md            # 说明文档
└── .gitignore          # Git忽略配置
```

## 打包为exe

### 安装PyInstaller

```bash
pip install pyinstaller
```

### 打包命令

```bash
pyinstaller --onefile --noconsole --name NCMDecrypt ncm_decrypt_gui.py
```

参数说明：
- `--onefile` - 打包为单个exe文件
- `--noconsole` - 运行时不显示终端窗口
- `--name` - 输出文件名

### 打包产物

打包完成后，在 `dist/` 目录下生成 `NCMDecrypt.exe`。

### 分发说明

只需分发 `NCMDecrypt.exe` 即可在不同电脑上使用，所有功能已内置。

## 免责条款

**本工具仅用于学习和研究目的。**

使用本工具前请注意：

1. ❌ **禁止传播** - 未经授权传播解密后的音乐是违法行为
2. ⚠️ **版权风险** - 解密受版权保护的音乐文件可能涉及法律问题
3. ✅ **个人使用** - 请仅将解密后的文件用于个人学习或备份
4. 📜 **法律责任** - 本工具不承担任何法律责任

继续使用即表示您同意以上条款。

## 技术原理

NCM文件实际上是一个加密的容器文件，其结构如下：

1. **文件头** - 8字节魔数 `CTENFDAM`
2. **RC4密钥** - 使用AES加密的RC4密钥
3. **元数据** - 包含歌曲信息的JSON数据（AES加密+base64编码）
4. **封面图片** - JPG/PNG格式的专辑封面
5. **音乐数据** - 使用RC4加密的音频数据

解密流程：
1. 读取并解析NCM文件结构
2. 使用AES解密RC4密钥
3. 使用RC4解密音乐数据
4. 将解密后的数据保存为标准音频格式
5. 使用mutagen库嵌入元数据和封面

## 常见问题

### Q: 解密失败怎么办？
A: 请确保：
- NCM文件完整未损坏
- 有足够的磁盘空间
- 输出目录有写入权限

### Q: 为什么右键菜单不生效？
A: 请尝试：
1. 以管理员身份运行程序
2. 重新启用/禁用右键菜单
3. 重启文件资源管理器

### Q: 解密后的文件在哪里？
A: 
- 主程序：保存在您选择的输出目录
- 右键菜单：保存在NCM文件同级目录

### Q: 如何更新到新版本？
A: 
1. 备份您的配置文件 `ncm_config.json`（如有）
2. 替换新的exe文件
3. 重新启用右键菜单（如需）

## 更新日志

### v1.0 (2024-03-29)
- 初始版本发布
- 支持批量解密
- 支持右键菜单集成
- 支持多种输出格式
- 自动保留元数据和封面

## 联系方式

- GitHub: https://github.com/TEWER816/ncm_decrypt_gui.git
- 问题反馈: 请在GitHub Issues中提交

## 许可证

MIT License

---

*本工具仅供学习交流，请勿用于商业用途。如侵犯到您的权益，请联系删除。*
