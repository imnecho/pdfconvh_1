# PDF to Markdown Converter v2.0

A powerful web-based PDF to Markdown converter powered by llama.cpp and vision-capable language models.

## ✨ Features

- 🤖 **Direct llama.cpp Integration** - Full control over model server with 15+ parameters
- 📄 **Vision Model Support** - Use multimodal models with mmproj for image-rich PDFs
- ⚡ **Parallel Processing** - Batch conversion with slot-based parallel processing
- 🎯 **Zero Token Explosion** - Uses file:// URLs instead of base64 encoding
- 🌡️ **Temperature Throttling** - Automatic GPU temperature management
- 📊 **Real-time Monitoring** - Live VRAM, RAM, and GPU temperature tracking
- 🎨 **Modern Web UI** - Clean, responsive interface with all controls
- 🔧 **Highly Configurable** - 15+ llama.cpp parameters accessible via UI
- 💾 **Template System** - Save and reuse conversion instructions

## 🚀 Quick Start

### Prerequisites

- Python 3.10 or higher
- llama.cpp compiled with server support
- GGUF model file (vision-capable recommended)
- NVIDIA GPU with CUDA (optional, for GPU acceleration)

### Installation

1. **Clone or download this repository**

2. **Install Python dependencies**
```bash
pip install -r requirements.txt
```

3. **Configure the application**

Edit `config.json` to set your default directories:
```json
{
  "models": {
    "model_directory": "C:\\AI_Models",
    "mmproj_directory": "C:\\AI_Models"
  }
}
```

4. **Run the application**
```bash
python app.py
```

5. **Open in browser**
```
http://localhost:5000
```

## 📁 Project Structure

```
pdf_to_markdown_converter/
├── app.py                          # Flask application entry point
├── config.json                     # Configuration file
├── requirements.txt                # Python dependencies
│
├── backend/                        # Backend Python modules
│   ├── infrastructure/             # Core infrastructure
│   │   ├── config_manager.py
│   │   ├── state_manager.py
│   │   └── error_handler.py
│   │
│   ├── core/                       # Core processing logic
│   │   ├── llama_server_manager.py # Server lifecycle management
│   │   ├── conversion_engine.py    # PDF conversion engine
│   │   ├── pdf_splitter.py         # PDF splitting
│   │   └── merger.py               # Result merging
│   │
│   ├── models/                     # Model management
│   │   └── model_scanner.py        # GGUF/mmproj scanner
│   │
│   └── monitoring/                 # System monitoring
│       ├── system_monitor.py       # GPU/RAM monitoring
│       └── throttle_controller.py  # Temperature throttling
│
└── frontend/                       # Frontend (Flask routes + static files)
    ├── routes.py                   # API routes
    │
    ├── templates/                  # HTML templates
    │   ├── base.html
    │   ├── index.html
    │   └── config.html
    │
    └── static/                     # Static assets
        ├── css/
        │   └── main.css
        │
        └── js/
            ├── utils.js
            ├── model_selector.js
            ├── server_control.js
            ├── monitoring.js
            ├── conversion.js
            └── main.js
```

## 🔧 Configuration

### config.json

Key configuration sections:

#### llama.cpp Server
```json
{
  "llama_server": {
    "host": "127.0.0.1",
    "port": 8080,
    "ctx_size": 32768,
    "n_gpu_layers": -1,
    "temperature": 0.1,
    "max_new_tokens": 4096,
    ...
  }
}
```

#### Model Directories
```json
{
  "models": {
    "model_directory": "C:\\AI_Models",
    "mmproj_directory": "C:\\AI_Models"
  }
}
```

#### Monitoring
```json
{
  "monitoring": {
    "throttle_temperature": 79,
    "pause_temperature": 85,
    "cooldown_target": 79
  }
}
```

### Editing Configuration

1. Navigate to **Configuration** page in the web UI
2. Edit JSON directly in the editor
3. Click **Validate JSON** to check syntax
4. Click **Save Configuration** to persist changes

## 📖 Usage Guide

### 1. Configure llama.cpp

1. Enter the path to your `llama-server` executable
2. Click **Test** to validate the path

### 2. Select Model

1. Enter or browse to your model directory
2. Click **Scan** to discover GGUF files
3. Select a model from the dropdown
4. (Optional) Select an mmproj file for vision support

### 3. Configure Server Parameters

Adjust server parameters as needed:
- **GPU Layers**: Number of layers to offload to GPU (-1 = all)
- **Context Size**: Model context window
- **Temperature**: Sampling temperature
- **Batch Size**: Processing batch size
- **Cache Type**: KV cache quantization (FP16, q8_0, q4_0)
- **Mirostat**: Perplexity control parameters
- **Advanced**: Flash Attention, mlock, sampling options

### 4. Start Server

Click **▶️ Start Server** to launch llama.cpp with configured parameters.

### 5. Configure Conversion

1. **Input Directory**: Directory containing PDF files
2. **Output Directory**: Where to save converted files
3. **Output Format**: markdown, text, or json
4. **Instructions**: Custom conversion instructions (optional)

### 6. Start Conversion

Click **🚀 Start Conversion** to begin processing PDFs.

### 7. Monitor Progress

Watch real-time updates:
- **Progress Bar**: Overall completion percentage
- **Current File**: File being processed
- **Time Elapsed/Remaining**: Time tracking
- **System Stats**: VRAM, RAM, GPU temperature
- **Conversion Log**: Detailed processing log

## 🎯 Server Parameters Guide

### Core Parameters

| Parameter | Description | Default | Range |
|-----------|-------------|---------|-------|
| GPU Layers | Layers offloaded to GPU | -1 (all) | -1 to 999 |
| Context Size | Model context window | 32768 | 512 to 131072 |
| Threads | CPU threads | 8 | 1 to 64 |
| Batch Size | Processing batch size | 512 | 128 to 2048 |

### Generation Parameters

| Parameter | Description | Default | Range |
|-----------|-------------|---------|-------|
| Temperature | Sampling temperature | 0.1 | 0.0 to 2.0 |
| Max New Tokens | Maximum output tokens | 4096 | 128 to 32768 |
| Seed | Random seed | -1 (random) | -1 or positive |
| Cache Type | KV cache quantization | FP16 | FP16, q8_0, q4_0 |

### Mirostat Parameters

| Parameter | Description | Default | Range |
|-----------|-------------|---------|-------|
| Mode | Mirostat mode | 0 (off) | 0, 1, 2 |
| Tau | Target entropy | 5.0 | 0.0 to 10.0 |
| Eta | Learning rate | 0.1 | 0.0 to 1.0 |

### Advanced Features

| Feature | Description | Default |
|---------|-------------|---------|
| Flash Attention | Enable Flash Attention | Off |
| mlock | Lock model in RAM | Off |
| Do Sample | Enable sampling | On |

## 🌡️ Temperature Management

The system automatically manages GPU temperature:

- **Normal** (< 79°C): Full speed conversion
- **Throttling** (79-84°C): Applies delays between conversions
- **Paused** (≥ 85°C): Waits for cooldown to 79°C

Configure thresholds in `config.json`:
```json
{
  "monitoring": {
    "throttle_temperature": 79,
    "pause_temperature": 85,
    "cooldown_target": 79
  }
}
```

## 🔍 Troubleshooting

### Server Won't Start

1. Verify llama.cpp path is correct
2. Check model file exists and is valid GGUF
3. Ensure port 8080 is not in use
4. Check application logs: `app.log`

### Conversion Fails

1. Verify server is running
2. Check input directory contains PDFs
3. Review conversion log for errors
4. Ensure sufficient disk space in temp directory

### High Memory Usage

1. Reduce `ctx_size` in server parameters
2. Lower `batch_size` for parallel processing
3. Use quantized cache type (q8_0 or q4_0)

### GPU Temperature Issues

1. Lower `throttle_temperature` threshold
2. Reduce `n_gpu_layers` to offload less to GPU
3. Improve GPU cooling/ventilation

## 🔒 Security Notes

- This application runs locally only by default
- Flask secret key is auto-generated on first run
- No authentication is implemented (local use assumed)
- To expose externally, implement authentication first

## 🛠️ Development

### Requirements for Development

- Python 3.10+
- Modern web browser
- Text editor or IDE

### Running in Debug Mode

Edit `config.json`:
```json
{
  "flask": {
    "debug": true
  }
}
```

### Adding New Features

1. Backend: Add modules in `backend/`
2. API: Add routes in `frontend/routes.py`
3. Frontend: Add/modify templates and JavaScript

## 📝 License

This project is provided as-is for personal and educational use.

## 🙏 Acknowledgments

- Powered by [llama.cpp](https://github.com/ggerganov/llama.cpp)
- Built with Flask, PyMuPDF, and modern web technologies

## 📧 Support

For issues and questions, refer to:
- Application logs: `app.log`
- Configuration documentation above
- llama.cpp documentation for model-specific issues

---

**Version:** 2.0.0  
**Last Updated:** 2025-11-03
