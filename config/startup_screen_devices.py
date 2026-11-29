import argparse
import os
import sys

root_directory = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if root_directory not in sys.path:
    sys.path.insert(0, root_directory)

from my_modules.boteyes_capture import capture_screen, get_screens, resolve_screen, screen_label


def confirm_screen(screen):
    import tkinter as tk
    from PIL import ImageTk

    image = capture_screen(screen_path=screen['path'])
    image.thumbnail((960, 540))
    confirmed = False
    window = tk.Tk()
    window.title('Bot eyes - confirm the monitor')
    photo = ImageTk.PhotoImage(image)
    tk.Label(window, text=screen_label(screen)).pack(padx=12, pady=8)
    tk.Label(window, image=photo).pack(padx=12)

    def accept():
        nonlocal confirmed
        confirmed = True
        window.destroy()

    tk.Button(window, text='Use this monitor', command=accept).pack(side='left', padx=12, pady=12)
    tk.Button(window, text='Choose another', command=window.destroy).pack(side='right', padx=12, pady=12)
    window.mainloop()
    return confirmed


def ensure_screen_selected():
    while True:
        screens = get_screens()
        print('\nBot eyes monitors:')
        for index, screen in enumerate(screens):
            print(f"[{index}] {screen_label(screen)}\n    {screen['path']}")
        choice = input('\nChoose a monitor to preview, r to refresh, or s to skip bot eyes: ').strip().lower()
        if choice == 's':
            return ''
        if choice == 'r':
            continue
        if not choice.isdigit() or int(choice) >= len(screens):
            print('Choose one of the listed numbers.')
            continue
        selected = screens[int(choice)]
        try:
            if confirm_screen(selected):
                resolve_screen(selected['path'])
                return selected['path']
        except Exception as e:
            print(f'Could not confirm this monitor: {e}')


def main():
    parser = argparse.ArgumentParser(description='Choose and visually confirm the bot eyes monitor for this run.')
    parser.add_argument('--runtime-env-bat', help='Temporary launcher environment file')
    args = parser.parse_args()
    selected_path = ensure_screen_selected()
    os.environ['CHATZILLA_SCREEN_DEVICE_PATH'] = selected_path
    if args.runtime_env_bat:
        from config.startup_audio_devices import write_runtime_env_bat
        write_runtime_env_bat(args.runtime_env_bat, 'CHATZILLA_SCREEN_DEVICE_PATH', selected_path)
    print('Bot eyes monitor confirmed for this run.' if selected_path else 'Bot eyes skipped for this run.')


if __name__ == '__main__':
    main()
