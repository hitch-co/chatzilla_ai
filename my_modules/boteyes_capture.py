import argparse
import base64
import io
import math
import time
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path


def get_screens():
    import ctypes
    import win32api

    ctypes.windll.shcore.SetProcessDpiAwareness(2)
    screens = []
    for handle, _, _ in win32api.EnumDisplayMonitors():
        info = win32api.GetMonitorInfo(handle)
        index = 0
        while True:
            try:
                monitor = win32api.EnumDisplayDevices(info['Device'], index, 1)
            except win32api.error:
                break
            if monitor.StateFlags & 1 and monitor.DeviceID:
                screens.append({
                    'path': monitor.DeviceID,
                    'name': monitor.DeviceString,
                    'gdi_name': info['Device'],
                    'rect': info['Monitor'],
                    'primary': bool(info['Flags'] & 1)
                })
            index += 1
    return sorted(screens, key=lambda screen: screen['path'].casefold())


def resolve_screen(screen_path):
    matches = [screen for screen in get_screens() if screen['path'].casefold() == screen_path.casefold()]
    if len(matches) != 1:
        raise RuntimeError('The selected monitor is missing or ambiguous. Select it again.')
    return matches[0]


def screen_label(screen):
    model = screen['path'].split('#')[1]
    left, top, right, bottom = screen['rect']
    primary = ' | primary' if screen['primary'] else ''
    return f"{model} ({screen['name']}) | {right - left}x{bottom - top} at ({left},{top}){primary}"


def _create_camera_for_display(gdi_name):
    import dxcam
    from dxcam.core import Device, Output
    from dxcam.util.io import enum_dxgi_adapters

    # Fresh DXGI enumeration avoids DXcam's import-time output cache after display changes.
    matches = []
    for adapter in enum_dxgi_adapters():
        device = Device(adapter)
        for raw_output in device.enum_outputs():
            output = Output(raw_output)
            if output.attached_to_desktop and output.devicename == gdi_name:
                matches.append((device, output))
    if len(matches) != 1:
        raise RuntimeError('Could not match the selected monitor to one capture output.')
    device, output = matches[0]
    camera = dxcam.DXCamera(
        device=device, output=output, region=None,
        backend='dxgi', output_color='BGRA', processor_backend='numpy'
    )
    time.sleep(0.1)  # Match DXcam's post-create wait before the first grab.
    return camera


def capture_screen(device=0, screen=0, screen_path=None):
    import dxcam
    from PIL import Image

    if screen_path is not None:
        selected = resolve_screen(screen_path)
        camera = _create_camera_for_display(selected['gdi_name'])
    else:
        camera = dxcam.create(
            device_idx=device, output_idx=screen, backend='dxgi',
            output_color='BGRA', processor_backend='numpy'
        )
    with camera:
        frame = camera.grab(new_frame_only=False)
        if frame is None:
            raise RuntimeError(f'No frame captured from device {device}, screen {screen}')
        height, width = frame.shape[:2]
        image = Image.frombytes('RGB', (width, height), frame.tobytes(), 'raw', 'BGRX')

    if screen_path is not None and resolve_screen(screen_path)['gdi_name'] != selected['gdi_name']:
        raise RuntimeError('Display mapping changed during capture. Select the monitor again.')
    image.thumbnail((1920, 1080), Image.Resampling.LANCZOS)
    return image


def image_data_url(image):
    buffer = io.BytesIO()
    image.save(buffer, format='JPEG', quality=85)
    return 'data:image/jpeg;base64,' + base64.b64encode(buffer.getvalue()).decode('ascii')


def main():
    parser = argparse.ArgumentParser(description='Capture one monitor without changing window focus.')
    parser.add_argument('--device', type=int, default=0, help='DXcam GPU index (default: 0)')
    parser.add_argument('--screen', type=int, default=0, help='DXcam output index, not Windows display number (default: 0)')
    parser.add_argument('--screen-path', help='Windows monitor interface path; overrides trial device/screen indices')
    parser.add_argument('--delay', type=float, default=10, help='Seconds to return to the game before capture (default: 10)')
    parser.add_argument('--output', type=Path, required=True, help='JPEG output path; overwritten only after capture succeeds')
    args = parser.parse_args()
    if args.device < 0 or args.screen < 0:
        parser.error('--device and --screen must be nonnegative')
    if not math.isfinite(args.delay) or args.delay < 0:
        parser.error('--delay must be a finite, nonnegative number')
    if not args.output.parent.is_dir():
        parser.error('--output parent directory must already exist')

    try:
        dxcam_version = version('dxcam')
    except PackageNotFoundError:
        parser.error('DXcam is not installed. Run: python -m pip install "dxcam==0.3.0" "numpy==1.26.2"')

    print(f'DXcam {dxcam_version} | device {args.device}, screen {args.screen}', flush=True)
    print(f'Capture in {args.delay:g} seconds. Return to your game now.', flush=True)
    time.sleep(args.delay)
    started = time.perf_counter()
    image = capture_screen(device=args.device, screen=args.screen, screen_path=args.screen_path)
    elapsed = time.perf_counter() - started
    image.save(args.output, format='JPEG', quality=85)
    print(f'Saved: {args.output.resolve()}')
    print(f'{image.width} x {image.height} | {args.output.stat().st_size} bytes | capture/conversion {elapsed:.3f}s')


if __name__ == '__main__':
    main()
