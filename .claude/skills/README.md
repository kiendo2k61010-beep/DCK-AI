# Skill chuyên ngành cho Claude — DCK AI

Thư mục này chứa các **skill** của Claude Code cho các lĩnh vực của DCK AI: thiết kế vi mạch (IC),
thiết kế mạch in (PCB), lập trình nhúng và AI. Claude Code tự nạp các skill này khi làm việc trong
repo; Claude sẽ dùng skill phù hợp khi câu hỏi khớp với mô tả (tiếng Việt hoặc tiếng Anh), hoặc bạn
gọi trực tiếp bằng `/tên-skill`.

| Skill | Dùng khi | Công cụ / mẫu kèm theo |
|---|---|---|
| `verilog-rtl` | Thiết kế số, FPGA, Verilog/SystemVerilog, testbench, CDC | `scripts/sim.sh`, `lint.sh`, `synth.sh`; mẫu FIFO + testbench tự kiểm tra, bộ đồng bộ CDC |
| `analog-ic-spice` | Mạch tương tự, op-amp, SPICE, gm/Id, layout analog | `scripts/opamp_calc.py` (tính kích thước op-amp 2 tầng), netlist OTA cho ngspice |
| `ic-physical-design` | RTL → GDS, STA setup/hold, DRC/LVS, tapeout | Mẫu SDC, cấu hình OpenLane 2 |
| `pcb-design` | Schematic, layout, trở kháng, EMC, DFM, xuất Gerber | `scripts/pcb_calc.py` (IPC-2221, microstrip, stripline, cặp vi sai, via, skew), checklist review, lệnh `kicad-cli` |
| `embedded-firmware` | Vi điều khiển STM32/ESP32/RP2040, driver, ngắt, RTOS, bring-up | Ring buffer an toàn với ISR + test |
| `ml-model-training` | Huấn luyện / fine-tune / triển khai mô hình, TinyML | `scripts/train_template.py` (PyTorch, có early stopping, xuất ONNX) |
| `ai-web-integration` | Chatbot / trợ lý AI cho website, RAG trên tài liệu công ty | Backend FastAPI + Claude (streaming), widget chat nhúng 1 dòng, test offline |

## Chạy thử nhanh

```bash
python3 .claude/skills/pcb-design/scripts/pcb_calc.py microstrip --z0 50 --h 0.2 --er 4.3
python3 .claude/skills/analog-ic-spice/scripts/opamp_calc.py --selftest
cd .claude/skills/ai-web-integration/templates/chat-backend && pip install -r requirements.txt && pytest -q
```

Các script Verilog/SPICE cần cài công cụ mã nguồn mở: `apt install iverilog verilator yosys ngspice`
(hoặc bộ OSS CAD Suite).

## Dùng skill ở nơi khác

- **Claude Code ở repo khác / mọi repo**: chép thư mục skill vào `~/.claude/skills/` (cá nhân) hoặc
  `.claude/skills/` của repo đó.
- **Ứng dụng Claude (claude.ai)**: nén từng thư mục skill thành file `.zip` (thư mục chứa `SKILL.md`
  nằm ở gốc file zip) rồi tải lên trong phần cài đặt Skills của ứng dụng.

## Plugin bổ sung từ thư viện plugin

Các plugin sau trong thư viện plugin của Claude bổ sung tốt cho các skill trên (cài từ ứng dụng):
`hdldiagZero` (vẽ sơ đồ khối RTL/SoC), `ESP32-AI-Agent-Skill` (ESP32), `huggingface-skills`
(huấn luyện mô hình trên Hugging Face), `llm-secure-patterns` (bảo mật ứng dụng LLM),
`Engineering` (kiến trúc, debug, tài liệu kỹ thuật).
