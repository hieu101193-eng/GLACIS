# Thành phần bên thứ ba

Giấy phép MIT trong `LICENSE` chỉ áp dụng cho code của GLACIS. Các thành phần dưới đây giữ giấy phép riêng của chúng.

## LibreHardwareMonitor — `lhm/`

- Nguồn: https://github.com/LibreHardwareMonitor/LibreHardwareMonitor
- Giấy phép: **Mozilla Public License 2.0** — https://mozilla.org/MPL/2.0/
- Mã nguồn của các DLL này lấy tại kho trên. GLACIS dùng nguyên bản, không sửa.
- Các DLL phụ thuộc đi kèm (`HidSharp`, `BlackSharp.Core`, `DiskInfoToolkit`, `RAMSPDToolkit-NDD`, `System.*`, `Microsoft.Bcl.*`) giữ giấy phép của tác giả tương ứng (Apache-2.0 / MIT / MPL-2.0), xem trang dự án của từng thư viện.

## PresentMon — `tools/PresentMon.exe`

- Nguồn: https://github.com/GameTechDev/PresentMon
- Giấy phép: **MIT**, Copyright (C) Intel Corporation — https://github.com/GameTechDev/PresentMon/blob/main/LICENSE.txt

## PawnIO (không nằm trong repo)

- Bộ cài tự tải khi máy thiếu: https://github.com/namazso/PawnIO.Setup — https://pawnio.eu

## Thư viện Python (`requirements.txt`)

Pillow, hidapi, pyusb, libusb-package, pynvml, pythonnet, pystray, pywebview, psutil, numpy — cài qua pip, giữ giấy phép riêng của từng gói.

## Tham khảo giao thức

Giao thức màn LCD / LED được tìm hiểu từ: OpenRGB-ASUS-LCD-Plugin (ImaEternal), X870E-LCD-Tool, CodeTorchAI/AorusLcd, OpenRGB.

## Nhãn hiệu & hình ảnh

ASUS, ROG, Aura, Armoury Crate là nhãn hiệu của ASUSTeK Computer Inc. GIGABYTE, AORUS là nhãn hiệu của GIGA-BYTE Technology Co., Ltd. NVIDIA, GeForce là nhãn hiệu của NVIDIA Corporation.
GLACIS là dự án cá nhân, **không liên kết và không được các hãng trên bảo trợ**. Ảnh sản phẩm trong `assets/` thuộc về chủ sở hữu tương ứng; nếu bạn là chủ sở hữu và muốn gỡ, hãy mở issue.
