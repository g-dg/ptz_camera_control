#!/usr/bin/env python3

import http.client
import json
import tkinter as tk
import tkinter.messagebox as messagebox
import tkinter.simpledialog as simpledialog
import traceback
from typing import Dict, Literal, Self


CONFIG_FILE = "./ptz_camera_control_config.json"


# region Constants


APP_NAME = "PTZOptics Camera G2 HTTP CGI Controller"
APP_AUTHOR = "Garnet DeGelder"
APP_VERSION = "1.0.0"

WINDOW_TITLE = f"{APP_NAME} v{APP_VERSION} by {APP_AUTHOR}"


HTTP_REQUEST_TIMEOUT = 1.0


CAMERA_NAME_DEFAULT = "Camera"
CAMERA_HTTP_HOST_DEFAULT = "127.0.0.1"
CAMERA_HTTP_PORT_DEFAULT = 80


PAN_SPEED_DEFAULT = 10
PAN_SPEED_MIN = 1
PAN_SPEED_MAX = 24

TILT_SPEED_DEFAULT = 10
TILT_SPEED_MIN = 1
TILT_SPEED_MAX = 20

ZOOM_SPEED_DEFAULT = 5
ZOOM_SPEED_MIN = 1
ZOOM_SPEED_MAX = 7

FOCUS_SPEED_DEFAULT = 5
FOCUS_SPEED_MIN = 1
FOCUS_SPEED_MAX = 7

PRESET_BANK_0_MIN = 0
PRESET_BANK_0_MAX = 89
PRESET_BANK_1_MIN = 100
PRESET_BANK_1_MAX = 254
PRESET_COUNT = (
    PRESET_BANK_0_MAX - PRESET_BANK_0_MIN
) + (
    PRESET_BANK_1_MAX - PRESET_BANK_1_MIN
) + 2

IMAGE_SETTING_VALUE_MIN = 0
IMAGE_SETTING_VALUE_MAX = 14


UI_BACKGROUND = "#000000"
UI_FOREGROUND = "#ffffff"
UI_BORDER = "#333333"
UI_BACKGROUND_ACTIVE = "#111111"
UI_FOREGROUND_ACTIVE = "#eeeeee"


DEBUG = False


# endregion


# region Config


class CameraConfig:
    name: str = ""
    host: str = CAMERA_HTTP_HOST_DEFAULT
    port: int = CAMERA_HTTP_PORT_DEFAULT
    presets: list[str] = []
    pan_speed: int = PAN_SPEED_DEFAULT
    tilt_speed: int = TILT_SPEED_DEFAULT
    zoom_speed: int = ZOOM_SPEED_DEFAULT
    focus_speed: int = FOCUS_SPEED_DEFAULT
    focus_locked: bool | None = None
    current_preset: int | None = None
    apply_initial_state: bool = False
    # brightness: int | None = None
    # saturation: int | None = None
    # contrast: int | None = None
    # sharpness: int | None = None
    # hue: int | None = None

    @classmethod
    def from_dict(cls, dict: dict) -> Self:
        self = cls()
        if "name" in dict:
            self.name = dict["name"]
        if "host" in dict:
            self.host = dict["host"]
        if "port" in dict:
            self.port = dict.get("port", self.port)
        if "presets" in dict:
            self.presets = dict.get("presets", self.presets)
        if "pan_speed" in dict:
            self.pan_speed = dict.get("pan_speed", self.pan_speed)
        if "tilt_speed" in dict:
            self.tilt_speed = dict.get("tilt_speed", self.tilt_speed)
        if "zoom_speed" in dict:
            self.zoom_speed = dict.get("zoom_speed", self.zoom_speed)
        if "focus_speed" in dict:
            self.focus_speed = dict.get("focus_speed", self.focus_speed)
        if "focus_locked" in dict:
            self.focus_locked = dict.get("focus_locked", self.focus_locked)
        if "current_preset" in dict:
            self.current_preset = dict.get(
                "current_preset", self.current_preset)
        if "apply_initial_state" in dict:
            self.apply_initial_state = dict.get(
                "apply_initial_state", self.apply_initial_state)
        # if "brightness" in dict:
        #     self.brightness = dict.get("brightness", self.brightness)
        # if "saturation" in dict:
        #     self.saturation = dict.get("saturation", self.saturation)
        # if "contrast" in dict:
        #     self.contrast = dict.get("contrast", self.contrast)
        # if "sharpness" in dict:
        #     self.sharpness = dict.get("sharpness", self.sharpness)
        # if "hue" in dict:
        #     self.hue = dict.get("hue", self.hue)

        return self

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "host": self.host,
            "port": self.port,
            "presets": self.presets,
            "pan_speed": self.pan_speed,
            "tilt_speed": self.tilt_speed,
            "zoom_speed": self.zoom_speed,
            "focus_speed": self.focus_speed,
            "focus_locked": self.focus_locked,
            "current_preset": self.current_preset,
            "apply_initial_state": self.apply_initial_state,
            # "brightness": self.brightness,
            # "saturation": self.saturation,
            # "contrast": self.contrast,
            # "sharpness": self.sharpness,
            # "hue": self.hue,
        }


class Config:
    cameras: list[CameraConfig] = [
        CameraConfig.from_dict({
            "name": CAMERA_NAME_DEFAULT,
            "host": CAMERA_HTTP_HOST_DEFAULT,
        })
    ]
    current_camera: str | None = CAMERA_NAME_DEFAULT
    default_camera: str | None = None

    @classmethod
    def load(cls) -> Self:
        self = cls()

        config_dict: dict | None = None
        try:
            with open(CONFIG_FILE, "r") as file:
                config_dict = json.load(file)
        except FileNotFoundError:
            pass
        except json.JSONDecodeError as e:
            if DEBUG:
                traceback.print_exc()
            messagebox.showerror(
                title=WINDOW_TITLE,
                message=f"Error loading config file.",
                detail=f"{type(e).__name__}: {e}",
            )
            raise

        if config_dict is not None:
            self.cameras = [
                CameraConfig.from_dict(camera_config)
                for camera_config
                in config_dict["cameras"]
            ]
            self.current_camera = config_dict.get(
                "current_camera", self.current_camera)
            self.default_camera = config_dict.get(
                "default_camera", self.default_camera)

        return self

    def save(self) -> Self:
        config_json = json.dumps(
            {
                "cameras": [
                    camera_config.to_dict()
                    for camera_config
                    in self.cameras
                ],
                "current_camera": self.current_camera,
                "default_camera": self.default_camera,
            },
            indent="\t",
        )

        with open(CONFIG_FILE, "w") as file:
            file.write(config_json)

        return self


# endregion


config = Config.load()


# region State


class CameraState:
    config: CameraConfig

    selected_preset: int | None = None

    focus_locked: bool = False

    def __init__(self, camera_config: CameraConfig):
        self.config = camera_config

        if camera_config.focus_locked is not None:
            self.focus_locked = camera_config.focus_locked

        if camera_config.current_preset is not None:
            self.selected_preset = camera_config.current_preset

    def recall_preset(
        self,
        preset_number: int,
    ) -> None:
        CameraApi(self).preset_recall(preset_number)
        self.selected_preset = preset_number

        if self.config.current_preset is not None:
            self.config.current_preset = preset_number

        ui.update()

    def recall_current_preset(self) -> None:
        if self.selected_preset is not None:
            self.recall_preset(self.selected_preset)

    def set_preset(
        self,
        preset_number: int,
    ) -> None:
        new_preset_name = simpledialog.askstring(
            parent=ui.root,
            title=WINDOW_TITLE,
            prompt=f"Save current camera position as preset {preset_number + 1}?\n\nName:",
            initialvalue=(
                self.config.presets[preset_number]
                if preset_number < len(self.config.presets)
                else ""
            ),
        )
        if new_preset_name is None:
            return

        CameraApi(self).preset_set(preset_number)

        while len(self.config.presets) < preset_number + 1:
            self.config.presets.append("")

        self.config.presets[preset_number] = new_preset_name

        while (
            len(self.config.presets) > 0
            and self.config.presets[-1] == ""
        ):
            self.config.presets.pop()

        ui.update()

    def pan_tilt(
        self,
        direction: Literal[
            "up", "down", "left", "right", "leftup", "rightup", "leftdown", "rightdown"
        ],
    ) -> None:
        CameraApi(self).pan_tilt(direction)

    def pan_tilt_stop(self) -> None:
        CameraApi(self).pan_tilt_stop()

    def zoom(
        self,
        direction: Literal[
            "in", "out"
        ],
    ) -> None:
        CameraApi(self).zoom(direction)

    def zoom_stop(self) -> None:
        CameraApi(self).zoom_stop()

    def focus(
        self,
        direction: Literal[
            "in", "out"
        ],
    ) -> None:
        CameraApi(self).focus(direction)

    def focus_stop(self) -> None:
        CameraApi(self).focus_stop()

    def set_focus_locked(
        self,
        focus_locked: bool,
    ) -> None:
        self.focus_locked = focus_locked

        if self.config.focus_locked is not None:
            self.config.focus_locked = focus_locked

        CameraApi(self).set_focus_lock(focus_locked)

        ui.update()

    def set_pan_speed(
        self,
        speed: int,
    ) -> None:
        self.config.pan_speed = speed

    def set_tilt_speed(
        self,
        speed: int,
    ) -> None:
        self.config.tilt_speed = speed

    def set_zoom_speed(
        self,
        speed: int,
    ) -> None:
        self.config.zoom_speed = speed

    def set_focus_speed(
        self,
        speed: int,
    ) -> None:
        self.config.focus_speed = speed


camera_states: list[CameraState] = [
    CameraState(camera_config)
    for camera_config
    in config.cameras
]

current_camera: CameraState = (
    next(
        (
            state
            for state
            in camera_states
            if state.config.name == config.default_camera
        ),
        next(
            (
                state
                for state
                in camera_states
                if state.config.name == config.current_camera
            ),
            camera_states[0]
        )
    )
)


def set_camera(camera: CameraState) -> None:
    global config
    global current_camera

    current_camera = camera

    if config.current_camera is not None:
        config.current_camera = camera.config.name

    ui.update()


def set_initial_camera_states() -> None:
    global camera_states

    for camera_state in camera_states:
        if camera_state.config.apply_initial_state:
            camera_api = CameraApi(camera_state)
            camera_api.throw_on_error = True
            camera_api.show_messagebox_on_error = False

            try:
                if camera_state.config.current_preset is not None:
                    camera_api.preset_recall(
                        camera_state.config.current_preset
                    )
                    camera_state.selected_preset = camera_state.config.current_preset

                if camera_state.config.focus_locked is not None:
                    camera_api.set_focus_lock(
                        camera_state.focus_locked
                    )

            except Exception as e:
                if DEBUG:
                    traceback.print_exc()
                messagebox.showerror(
                    WINDOW_TITLE,
                    f"Error connecting to camera \"{camera_state.config.name}\".",
                    detail=f"{type(e).__name__}: {e}"
                )


# endregion


# region API


class CameraApi:
    camera: CameraState

    request_timeout: float | None = HTTP_REQUEST_TIMEOUT

    throw_on_error: bool = False
    show_messagebox_on_error: bool = True

    def __init__(self, camera_state: CameraState):
        self.camera = camera_state

    def api_request(self, *args: str) -> None:
        url = f"/cgi-bin/{args[0]}.cgi?{"&".join(list(args)[1:])}"
        if DEBUG:
            print(
                f"GET http://{self.camera.config.host}:{self.camera.config.port}{url}"
            )

        conn = http.client.HTTPConnection(
            host=self.camera.config.host,
            port=self.camera.config.port,
            timeout=self.request_timeout
        )
        try:
            conn.request("GET", url)
        except Exception as e:
            if DEBUG:
                traceback.print_exc()
            if self.show_messagebox_on_error:
                messagebox.showerror(
                    title=WINDOW_TITLE,
                    message=f"Error sending command to camera \"{self.camera.config.name}\".",
                    detail=f"{type(e).__name__}: {e}"
                )
            if self.throw_on_error:
                raise
        finally:
            conn.close()

    def pan_tilt(
        self,
        direction: Literal[
            "up", "down", "left", "right", "leftup", "rightup", "leftdown", "rightdown"
        ],
    ) -> None:
        assert (
            PAN_SPEED_MIN <= self.camera.config.pan_speed <= PAN_SPEED_MAX
        ), f"Pan speed {self.camera.config.pan_speed} out of range (min: {PAN_SPEED_MIN}, max: {PAN_SPEED_MAX})."
        assert (
            TILT_SPEED_MIN <= self.camera.config.tilt_speed <= TILT_SPEED_MAX
        ), f"Pan speed {self.camera.config.tilt_speed} out of range (min: {TILT_SPEED_MIN}, max: {TILT_SPEED_MAX})."

        self.api_request(
            "ptzctrl",
            "ptzcmd",
            direction,
            str(self.camera.config.pan_speed),
            str(self.camera.config.tilt_speed),
        )

    def pan_tilt_stop(self) -> None:
        assert (
            PAN_SPEED_MIN <= self.camera.config.pan_speed <= PAN_SPEED_MAX
        ), f"Pan speed {self.camera.config.pan_speed} out of range (min: {PAN_SPEED_MIN}, max: {PAN_SPEED_MAX})."
        assert (
            TILT_SPEED_MIN <= self.camera.config.tilt_speed <= TILT_SPEED_MAX
        ), f"Pan speed {self.camera.config.tilt_speed} out of range (min: {TILT_SPEED_MIN}, max: {TILT_SPEED_MAX})."

        self.api_request(
            "ptzctrl",
            "ptzcmd",
            "ptzstop",
            str(self.camera.config.pan_speed),
            str(self.camera.config.tilt_speed),
        )

    def zoom(
        self,
        direction: Literal[
            "in", "out"
        ],
    ) -> None:
        assert (
            ZOOM_SPEED_MIN <= self.camera.config.zoom_speed <= ZOOM_SPEED_MAX
        ), f"Zoom speed {self.camera.config.zoom_speed} out of range (min: {ZOOM_SPEED_MIN}, max: {ZOOM_SPEED_MAX})."

        self.api_request(
            "ptzctrl",
            "ptzcmd",
            f"zoom{direction}",
            str(self.camera.config.zoom_speed),
        )

    def zoom_stop(
        self,
    ) -> None:
        assert (
            ZOOM_SPEED_MIN <= self.camera.config.zoom_speed <= ZOOM_SPEED_MAX
        ), f"Zoom speed {self.camera.config.zoom_speed} out of range (min: {ZOOM_SPEED_MIN}, max: {ZOOM_SPEED_MAX})."

        self.api_request(
            "ptzctrl",
            "ptzcmd",
            "zoomstop",
            str(self.camera.config.zoom_speed),
        )

    def focus(
        self,
        direction: Literal[
            "in", "out"
        ],
    ) -> None:
        assert (
            FOCUS_SPEED_MIN <= self.camera.config.focus_speed <= FOCUS_SPEED_MAX
        ), f"Focus speed {self.camera.config.focus_speed} out of range (min: {FOCUS_SPEED_MIN}, max: {FOCUS_SPEED_MAX})."

        self.api_request(
            "ptzctrl",
            "ptzcmd",
            f"focus{direction}",
            str(self.camera.config.focus_speed),
        )

    def focus_stop(self) -> None:
        assert (
            FOCUS_SPEED_MIN <= self.camera.config.focus_speed <= FOCUS_SPEED_MAX
        ), f"Focus speed {self.camera.config.focus_speed} out of range (min: {FOCUS_SPEED_MIN}, max: {FOCUS_SPEED_MAX})."

        self.api_request(
            "ptzctrl",
            "ptzcmd",
            "focusstop",
            str(self.camera.config.focus_speed),
        )

    def set_focus_lock(
        self,
        lock: bool,
    ) -> None:
        self.api_request(
            "param",
            "ptzcmd",
            f"{"lock" if lock else "unlock"}_mfocus",
        )

    def home(self) -> None:
        self.api_request(
            "ptzctrl",
            "ptzcmd",
            "home",
        )

    def calibrate(self) -> None:
        self.api_request(
            "param",
            "pan_tiltdrive_reset",
        )

    def preset_recall(
        self,
        preset_number: int,
    ) -> None:
        if preset_number > PRESET_BANK_0_MAX - PRESET_BANK_0_MIN:
            preset_number = (
                preset_number - PRESET_BANK_0_MIN
            ) + (
                PRESET_BANK_1_MIN - PRESET_BANK_0_MAX - 1
            )

        assert (
            PRESET_BANK_0_MIN <= preset_number <= PRESET_BANK_0_MAX
            or PRESET_BANK_1_MIN <= preset_number <= PRESET_BANK_1_MAX
        ), f"Invalid preset index {preset_number} (bank 0 min: {PRESET_BANK_0_MIN}, bank 0 max: {PRESET_BANK_0_MAX}, bank 1 min: {PRESET_BANK_1_MIN}, bank 1 max: {PRESET_BANK_1_MAX})."

        self.api_request(
            "ptzctrl",
            "ptzcmd",
            "poscall",
            str(preset_number),
        )

    def preset_set(
        self,
        preset_number: int,
    ) -> None:
        if preset_number > PRESET_BANK_0_MAX - PRESET_BANK_0_MIN:
            preset_number = (
                preset_number - PRESET_BANK_0_MIN
            ) + (
                PRESET_BANK_1_MIN - PRESET_BANK_0_MAX - 1
            )

        assert (
            PRESET_BANK_0_MIN <= preset_number <= PRESET_BANK_0_MAX
            or PRESET_BANK_1_MIN <= preset_number <= PRESET_BANK_1_MAX
        ), f"Invalid preset index {preset_number} (bank 0 min: {PRESET_BANK_0_MIN}, bank 0 max: {PRESET_BANK_0_MAX}, bank 1 min: {PRESET_BANK_1_MIN}, bank 1 max: {PRESET_BANK_1_MAX})."

        self.api_request(
            "ptzctrl",
            "ptzcmd",
            "posset",
            str(preset_number),
        )

    def image_setting(
        self,
        property: Literal[
            "bright", "saturation", "contrast", "sharpness", "hue"
        ],
        value: int,
    ) -> None:
        assert (
            IMAGE_SETTING_VALUE_MIN <= value <= IMAGE_SETTING_VALUE_MAX
        ), f"Invalid image setting value {value} (min: {IMAGE_SETTING_VALUE_MIN}, max: {IMAGE_SETTING_VALUE_MAX})."

        self.api_request(
            "param",
            "post_image_value",
            property,
            str(value),
        )

    def exposure_setting(
        self,
        mode: Literal[
            "auto", "manual", "shutter", "iris", "bright"
        ],
    ) -> None:
        self.api_request(
            "param",
            "post_image_value",
            "aemode",
            mode,
        )

    def white_balance_setting(
        self,
        mode: Literal[
            "auto", "indoor", "outdoor", "onepush", "manual", "var", "trigger"
        ],
    ) -> None:
        self.api_request(
            "param",
            "post_image_value",
            "wbmode",
            mode,
        )


# endregion


# region UI


class UI:
    root: tk.Tk

    camera_select_buttons: Dict[CameraState, tk.Button] = dict()
    recall_current_preset_button: tk.Button | None = None
    lock_focus_checkbox_variable: tk.BooleanVar | None = None
    pan_speed_scale: tk.Scale | None = None
    tilt_speed_scale: tk.Scale | None = None
    zoom_speed_scale: tk.Scale | None = None
    focus_speed_scale: tk.Scale | None = None
    preset_recall_buttons: list[tk.Button] = []

    def __init__(self):
        self.build_root()

    def build_root(self):
        self.root = tk.Tk(
            className="garnetdg.cameracontroller"
        )
        self.root.title(WINDOW_TITLE)
        self.root.resizable(False, True)

        self.root.config(
            background=UI_BACKGROUND,
            padx=4,
            pady=4,
        )

        self.root.rowconfigure(1, weight=1)
        self.root.columnconfigure(0, weight=1)

        self.build_header()
        self.build_body()
        # self.build_footer()

    # region Header

    def build_header(self):
        self.header_frame = tk.Frame(
            self.root,
            self.frame_style,
            padx=4,
            pady=4,
        )
        self.header_frame.grid(row=0, column=0)

        self.camera_select_frame: tk.Frame | None = None

        self.add_camera_selector_buttons()

    def add_camera_selector_buttons(self):
        if self.camera_select_frame is not None:
            for child in self.camera_select_frame.winfo_children():
                child.destroy()
            self.camera_select_frame.destroy()

        self.camera_select_frame = tk.Frame(
            self.header_frame,
            self.frame_style,
            padx=4,
            pady=4,
        )
        self.camera_select_frame.grid(row=0, column=0, sticky=tk.NS)

        self.camera_select_buttons = dict()

        for index, camera in enumerate(camera_states):
            camera_select_button = tk.Button(
                self.camera_select_frame,
                self.button_style,
                text=camera.config.name,
                command=lambda camera=camera: set_camera(camera),
                wraplength=256,
            )
            self.camera_select_buttons[camera] = camera_select_button
            camera_select_button.grid(row=0, column=index)

    # endregion

    # region Body

    def build_body(self):
        self.body_frame = tk.Frame(
            self.root,
            self.frame_style,
            padx=4,
            pady=4,
        )
        self.body_frame.grid(row=1, column=0, sticky=tk.NSEW)
        self.body_frame.rowconfigure(0, weight=1)
        self.body_frame.columnconfigure(0, weight=1)
        self.body_frame.columnconfigure(1, weight=1)

        self.build_camera_controls()
        self.build_preset_controls()

    # region Camera controls

    def build_camera_controls(self):
        self.camera_controls_frame = tk.Frame(
            self.body_frame,
            self.frame_style,
        )
        self.camera_controls_frame.grid(row=0, column=0)

        self.build_pan_tilt_zoom_controls()
        self.build_focus_controls()
        self.build_speed_controls()

    def build_pan_tilt_zoom_controls(self):
        self.pan_tilt_zoom_frame = tk.Frame(
            self.camera_controls_frame,
            self.frame_style,
        )
        self.pan_tilt_zoom_frame.grid(row=0, column=0, sticky=tk.NSEW)

        self.build_pan_tilt_controls()
        self.build_zoom_controls()

    # region Pan/tilt controls

    def build_pan_tilt_controls(self):
        self.pan_tilt_frame = tk.Frame(
            self.pan_tilt_zoom_frame,
            self.frame_style,
            padx=4,
            pady=4,
        )
        self.pan_tilt_frame.grid(row=0, column=0, sticky=tk.NSEW)

        PAN_TILT_BUTTON_WIDTH = 5
        PAN_TILT_BUTTON_HEIGHT = 3

        self.up_button = tk.Button(
            self.pan_tilt_frame,
            self.button_style,
            text="^^",
            width=PAN_TILT_BUTTON_WIDTH,
            height=PAN_TILT_BUTTON_HEIGHT,
        )
        self.up_button.grid(row=0, column=1, sticky=tk.NSEW)
        self.up_button.bind(
            "<Button-1>",
            lambda _: current_camera.pan_tilt("up")
        )
        self.up_button.bind(
            "<ButtonRelease-1>",
            lambda _: current_camera.pan_tilt_stop()
        )

        self.down_button = tk.Button(
            self.pan_tilt_frame,
            self.button_style,
            text="vv",
            width=PAN_TILT_BUTTON_WIDTH,
            height=PAN_TILT_BUTTON_HEIGHT,
        )
        self.down_button.grid(row=2, column=1, sticky=tk.NSEW)
        self.down_button.bind(
            "<Button-1>",
            lambda _: current_camera.pan_tilt("down")
        )
        self.down_button.bind(
            "<ButtonRelease-1>",
            lambda _: current_camera.pan_tilt_stop()
        )

        self.left_button = tk.Button(
            self.pan_tilt_frame,
            self.button_style,
            text="<<",
            width=PAN_TILT_BUTTON_WIDTH,
            height=PAN_TILT_BUTTON_HEIGHT,
        )
        self.left_button.grid(row=1, column=0, sticky=tk.NSEW)
        self.left_button.bind(
            "<Button-1>",
            lambda _: current_camera.pan_tilt("left")
        )
        self.left_button.bind(
            "<ButtonRelease-1>",
            lambda _: current_camera.pan_tilt_stop()
        )

        self.right_button = tk.Button(
            self.pan_tilt_frame,
            self.button_style,
            text=">>",
            width=PAN_TILT_BUTTON_WIDTH,
            height=PAN_TILT_BUTTON_HEIGHT,
        )
        self.right_button.grid(row=1, column=2, sticky=tk.NSEW)
        self.right_button.bind(
            "<Button-1>",
            lambda _: current_camera.pan_tilt("right")
        )
        self.right_button.bind(
            "<ButtonRelease-1>",
            lambda _: current_camera.pan_tilt_stop()
        )

        self.leftup_button = tk.Button(
            self.pan_tilt_frame,
            self.button_style,
            text="<^",
            width=PAN_TILT_BUTTON_WIDTH,
            height=PAN_TILT_BUTTON_HEIGHT,
        )
        self.leftup_button.grid(row=0, column=0, sticky=tk.NSEW)
        self.leftup_button.bind(
            "<Button-1>",
            lambda _: current_camera.pan_tilt("leftup")
        )
        self.leftup_button.bind(
            "<ButtonRelease-1>",
            lambda _: current_camera.pan_tilt_stop()
        )

        self.rightup_button = tk.Button(
            self.pan_tilt_frame,
            self.button_style,
            text="^>",
            width=PAN_TILT_BUTTON_WIDTH,
            height=PAN_TILT_BUTTON_HEIGHT,
        )
        self.rightup_button.grid(row=0, column=2, sticky=tk.NSEW)
        self.rightup_button.bind(
            "<Button-1>",
            lambda _: current_camera.pan_tilt("rightup")
        )
        self.rightup_button.bind(
            "<ButtonRelease-1>",
            lambda _: current_camera.pan_tilt_stop()
        )

        self.leftdown_button = tk.Button(
            self.pan_tilt_frame,
            self.button_style,
            text="<v",
            width=PAN_TILT_BUTTON_WIDTH,
            height=PAN_TILT_BUTTON_HEIGHT,
        )
        self.leftdown_button.grid(row=2, column=0, sticky=tk.NSEW)
        self.leftdown_button.bind(
            "<Button-1>",
            lambda _: current_camera.pan_tilt("leftdown")
        )
        self.leftdown_button.bind(
            "<ButtonRelease-1>",
            lambda _: current_camera.pan_tilt_stop()
        )

        self.rightdown_button = tk.Button(
            self.pan_tilt_frame,
            self.button_style,
            text="v>",
            width=PAN_TILT_BUTTON_WIDTH,
            height=PAN_TILT_BUTTON_HEIGHT,
        )
        self.rightdown_button.grid(row=2, column=2, sticky=tk.NSEW)
        self.rightdown_button.bind(
            "<Button-1>",
            lambda _: current_camera.pan_tilt("rightdown")
        )
        self.rightdown_button.bind(
            "<ButtonRelease-1>",
            lambda _: current_camera.pan_tilt_stop()
        )

        self.recall_current_preset_button = tk.Button(
            self.pan_tilt_frame,
            self.button_style,
            text="",
            command=lambda: current_camera.recall_current_preset(),
            width=PAN_TILT_BUTTON_WIDTH,
            height=PAN_TILT_BUTTON_HEIGHT,
            wraplength=PAN_TILT_BUTTON_WIDTH * 12,
        )
        self.recall_current_preset_button.grid(row=1, column=1, sticky=tk.NSEW)

    # endregion

    # region Zoom controls

    def build_zoom_controls(self):
        self.zoom_frame = tk.Frame(
            self.pan_tilt_zoom_frame,
            self.frame_style,
            padx=4,
            pady=4,
        )
        self.zoom_frame.grid(row=0, column=1, sticky=tk.EW)

        self.zoom_in_button = tk.Button(
            self.zoom_frame,
            self.button_style,
            text="v\n>     <\n^",
        )
        self.zoom_in_button.grid(row=0, column=0, sticky=tk.NSEW)
        self.zoom_in_button.bind(
            "<Button-1>",
            lambda _: current_camera.zoom("in")
        )
        self.zoom_in_button.bind(
            "<ButtonRelease-1>",
            lambda _: current_camera.zoom_stop()
        )

        self.zoom_out_button = tk.Button(
            self.zoom_frame,
            self.button_style,
            text="^\n<     >\nv",
        )
        self.zoom_out_button.grid(row=1, column=0, sticky=tk.NSEW)
        self.zoom_out_button.bind(
            "<Button-1>",
            lambda _: current_camera.zoom("out")
        )
        self.zoom_out_button.bind(
            "<ButtonRelease-1>",
            lambda _: current_camera.zoom_stop()
        )

    # endregion

    # region Focus controls

    def build_focus_controls(self):
        self.focus_frame = tk.Frame(
            self.camera_controls_frame,
            self.frame_style,
        )
        self.focus_frame.grid(row=1, column=0, sticky=tk.NS)

        self.lock_focus_checkbox_variable = tk.BooleanVar(
            self.root
        )
        self.lock_focus_checkbox = tk.Checkbutton(
            self.focus_frame,
            self.checkbutton_style,
            text="Lock Focus",
            variable=self.lock_focus_checkbox_variable,
            command=lambda: current_camera.set_focus_locked(
                self.lock_focus_checkbox_variable.get()
                if self.lock_focus_checkbox_variable is not None
                else False
            ),
        )
        self.lock_focus_checkbox.grid(row=0, column=0, sticky=tk.NSEW)

        self.focus_control_frame = tk.Frame(
            self.focus_frame,
            self.frame_style,
            padx=4,
            pady=4,
        )
        self.focus_control_frame.grid(row=0, column=1, sticky=tk.NSEW)

        self.focus_in_button = tk.Button(
            self.focus_control_frame,
            self.button_style,
            text="Focus in",
        )
        self.focus_in_button.grid(row=0, column=0, sticky=tk.NSEW)
        self.focus_in_button.bind(
            "<Button-1>",
            lambda _: current_camera.focus("in")
        )
        self.focus_in_button.bind(
            "<ButtonRelease-1>",
            lambda _: current_camera.focus_stop()
        )

        self.focus_out_button = tk.Button(
            self.focus_control_frame,
            self.button_style,
            text="Focus out",
        )
        self.focus_out_button.grid(row=0, column=1, sticky=tk.NSEW)
        self.focus_out_button.bind(
            "<Button-1>",
            lambda _: current_camera.focus("out")
        )
        self.focus_out_button.bind(
            "<ButtonRelease-1>",
            lambda _: current_camera.focus_stop()
        )

    # endregion

    # region Speed controls

    def build_speed_controls(self):
        self.speed_frame = tk.Frame(
            self.camera_controls_frame,
            self.frame_style,
            padx=4,
            pady=4,
        )
        self.speed_frame.grid(row=2, column=0, sticky=tk.NS)

        self.pan_speed_label = tk.Label(
            self.speed_frame,
            self.label_style,
            text=" < > ",
        )
        self.pan_speed_label.grid(row=0, column=1, sticky=tk.NSEW)
        self.pan_speed_scale = tk.Scale(
            self.speed_frame,
            self.scale_style,
            from_=PAN_SPEED_MIN,
            to=PAN_SPEED_MAX,
            orient=tk.HORIZONTAL,
            resolution=1,
            command=lambda value: current_camera.set_pan_speed(int(value)),
        )
        self.pan_speed_scale.grid(row=0, column=0, sticky=tk.NSEW)

        self.tilt_speed_label = tk.Label(
            self.speed_frame,
            self.label_style,
            text=" ^ \n v ",
        )
        self.tilt_speed_label.grid(row=0, column=2, sticky=tk.NSEW)
        self.tilt_speed_scale = tk.Scale(
            self.speed_frame,
            self.scale_style,
            from_=TILT_SPEED_MIN,
            to=TILT_SPEED_MAX,
            orient=tk.HORIZONTAL,
            resolution=1,
            command=lambda value: current_camera.set_tilt_speed(int(value)),
        )
        self.tilt_speed_scale.grid(row=0, column=3, sticky=tk.NSEW)

        self.zoom_speed_label = tk.Label(
            self.speed_frame,
            self.label_style,
            text=" ++ \n -- ",
        )
        self.zoom_speed_label.grid(row=1, column=1, sticky=tk.NSEW)
        self.zoom_speed_scale = tk.Scale(
            self.speed_frame,
            self.scale_style,
            from_=ZOOM_SPEED_MIN,
            to=ZOOM_SPEED_MAX,
            orient=tk.HORIZONTAL,
            resolution=1,
            command=lambda value: current_camera.set_zoom_speed(int(value)),
        )
        self.zoom_speed_scale.grid(row=1, column=0, sticky=tk.NSEW)

        self.focus_speed_label = tk.Label(
            self.speed_frame,
            self.label_style,
            text=" +- ",
        )
        self.focus_speed_label.grid(row=1, column=2, sticky=tk.NSEW)
        self.focus_speed_scale = tk.Scale(
            self.speed_frame,
            self.scale_style,
            from_=FOCUS_SPEED_MIN,
            to=FOCUS_SPEED_MAX,
            orient=tk.HORIZONTAL,
            resolution=1,
            command=lambda value: current_camera.set_focus_speed(int(value)),
        )
        self.focus_speed_scale.grid(row=1, column=3, sticky=tk.NSEW)

    # endregion

    # endregion

    # region Presets

    def build_preset_controls(self):
        self.preset_frame = tk.Frame(
            self.body_frame,
            self.frame_style,
            padx=4,
            pady=4,
        )
        self.preset_frame.grid(row=0, column=1, sticky=tk.NSEW)
        self.preset_frame.rowconfigure(0, weight=1)
        self.preset_frame.columnconfigure(0, weight=1)

        self.preset_list_frame = tk.Frame(
            self.preset_frame,
            self.frame_sunken_border_style
        )
        self.preset_list_frame.grid(row=0, column=0, sticky=tk.NSEW)
        self.preset_list_frame.rowconfigure(0, weight=1)
        self.preset_list_frame.columnconfigure(0, weight=1)

        self.preset_list_canvas = tk.Canvas(
            self.preset_list_frame,
            self.canvas_style,
        )
        self.preset_list_canvas.grid(row=0, column=0, sticky=tk.NSEW)

        self.preset_list_scrollbar = tk.Scrollbar(
            self.preset_list_frame,
            self.scrollbar_style,
            orient=tk.VERTICAL,
            command=self.preset_list_canvas.yview,
        )
        self.preset_list_scrollbar.grid(row=0, column=1, sticky=tk.NS)

        self.preset_list_canvas.config(
            yscrollcommand=self.preset_list_scrollbar.set
        )

        self.preset_list_content = tk.Frame(
            self.preset_list_canvas,
            self.frame_style,
        )
        self.preset_list_content.columnconfigure(0, weight=1)

        self.preset_list_canvas_window = self.preset_list_canvas.create_window(
            (0, 0),
            window=self.preset_list_content,
            anchor="nw",
            width=self.preset_list_canvas.winfo_reqwidth(),
        )

        self.preset_list_content.bind(
            "<Configure>",
            lambda _: self.preset_list_canvas.configure(
                scrollregion=self.preset_list_canvas.bbox("all"),
            ),
        )

        self.preset_list_canvas.bind(
            "<Configure>",
            lambda event: self.preset_list_canvas.itemconfig(
                self.preset_list_canvas_window,
                width=event.width
            )
        )

        self.preset_recall_buttons: list[tk.Button] = []

        for preset_index in range(PRESET_COUNT):
            preset_recall_button = tk.Button(
                self.preset_list_content,
                self.button_style,
                command=lambda preset=preset_index: current_camera.recall_preset(
                    preset
                ),
            )
            preset_recall_button.grid(
                row=preset_index, column=0, sticky=tk.NSEW)
            self.preset_recall_buttons.append(preset_recall_button)

            preset_save_button = tk.Button(
                self.preset_list_content,
                self.button_style,
                text="Save",
                command=lambda preset=preset_index: current_camera.set_preset(
                    preset
                ),
            )
            preset_save_button.grid(row=preset_index, column=1, sticky=tk.E)

        UI.bind_scroll(self.preset_list_frame, self.preset_list_canvas)

    # endregion

    # endregion

    # region Footer

    def build_footer(self):
        self.footer_frame = tk.Frame(
            self.root,
            self.frame_style,
            padx=4,
            pady=4,
        )
        self.footer_frame.grid(row=3, column=0, sticky=tk.EW)
        for i in range(3):
            self.footer_frame.columnconfigure(i, weight=1)

        self.app_name_label = tk.Label(
            self.footer_frame,
            self.label_style,
            text=f"{APP_NAME}",
        )
        self.app_name_label.grid(row=0, column=0, sticky=tk.W)

        self.app_version_label = tk.Label(
            self.footer_frame,
            self.label_style,
            text=f"v{APP_VERSION}",
        )
        self.app_version_label.grid(row=0, column=1)

        self.app_author_label = tk.Label(
            self.footer_frame,
            self.label_style,
            text=f"by {APP_AUTHOR}",
        )
        self.app_author_label.grid(row=0, column=2, sticky=tk.E)

    # endregion

    # region UI updates

    def update(self):
        # Show selected camera
        for camera, button in self.camera_select_buttons.items():
            button.config(
                background=(
                    UI_FOREGROUND
                    if camera == current_camera
                    else UI_BACKGROUND
                ),
                foreground=(
                    UI_BACKGROUND
                    if camera == current_camera
                    else UI_FOREGROUND
                ),
                activebackground=(
                    UI_FOREGROUND_ACTIVE
                    if camera == current_camera
                    else UI_BACKGROUND_ACTIVE
                ),
                activeforeground=(
                    UI_BACKGROUND_ACTIVE
                    if camera == current_camera
                    else UI_FOREGROUND_ACTIVE
                ),
            )

        # Show current preset name on recall current preset button
        if self.recall_current_preset_button is not None:
            self.recall_current_preset_button.config(
                text=(
                    current_camera.config.presets[current_camera.selected_preset]
                    if (
                        current_camera.selected_preset is not None
                        and current_camera.selected_preset < len(
                            current_camera.config.presets
                        )
                    )
                    else ""
                ),
            )

        # Update focus lock checkbox
        if self.lock_focus_checkbox_variable is not None:
            self.lock_focus_checkbox_variable.set(current_camera.focus_locked)

        # Update speed scales
        if self.pan_speed_scale is not None:
            self.pan_speed_scale.set(current_camera.config.pan_speed)
        if self.tilt_speed_scale is not None:
            self.tilt_speed_scale.set(current_camera.config.tilt_speed)
        if self.zoom_speed_scale is not None:
            self.zoom_speed_scale.set(current_camera.config.zoom_speed)
        if self.focus_speed_scale is not None:
            self.focus_speed_scale.set(current_camera.config.focus_speed)

        # Set preset recall button names
        for preset_index, preset_recall_button in enumerate(self.preset_recall_buttons):
            preset_recall_button.config(
                text=(
                    current_camera.config.presets[preset_index]
                    if preset_index < len(current_camera.config.presets)
                    else ""
                ),
                background=(
                    UI_FOREGROUND
                    if preset_index == current_camera.selected_preset
                    else UI_BACKGROUND
                ),
                foreground=(
                    UI_BACKGROUND
                    if preset_index == current_camera.selected_preset
                    else UI_FOREGROUND
                ),
                activebackground=(
                    UI_FOREGROUND_ACTIVE
                    if preset_index == current_camera.selected_preset
                    else UI_BACKGROUND_ACTIVE
                ),
                activeforeground=(
                    UI_BACKGROUND_ACTIVE
                    if preset_index == current_camera.selected_preset
                    else UI_FOREGROUND_ACTIVE
                ),
            )

    # endregion

    def run(self):
        self.update()
        self.root.mainloop()

    # region Styling

    frame_style = {
        "background": UI_BACKGROUND,
    }

    frame_sunken_border_style = {
        **frame_style,
        "highlightbackground": UI_BACKGROUND,
        "highlightcolor": UI_BORDER,
        "borderwidth": 1,
        "relief": "sunken",
    }

    label_style = {
        "background": UI_BACKGROUND,
        "foreground": UI_FOREGROUND,
    }

    button_style = {
        "background": UI_BACKGROUND,
        "foreground": UI_FOREGROUND,
        "activebackground": UI_BACKGROUND_ACTIVE,
        "activeforeground": UI_FOREGROUND_ACTIVE,
        "highlightbackground": UI_BACKGROUND,
        "highlightcolor": UI_BORDER,
    }

    checkbutton_style = {
        "background": UI_BACKGROUND,
        "foreground": UI_FOREGROUND,
        "activebackground": UI_BACKGROUND_ACTIVE,
        "activeforeground": UI_FOREGROUND_ACTIVE,
        "highlightbackground": UI_BACKGROUND,
        "highlightcolor": UI_BACKGROUND,
        "selectcolor": UI_BACKGROUND,
    }

    scale_style = {
        "background": UI_BACKGROUND,
        "foreground": UI_FOREGROUND,
        "activebackground": UI_BACKGROUND_ACTIVE,
        "troughcolor": UI_BACKGROUND,
        "highlightbackground": UI_BACKGROUND,
        "highlightcolor": UI_BORDER,
    }

    canvas_style = {
        "background": UI_BACKGROUND,
        "borderwidth": 0,
        "relief": "flat",
        "highlightbackground": UI_BACKGROUND,
        "highlightcolor": UI_BACKGROUND,
    }

    scrollbar_style = {
        "background": UI_BACKGROUND_ACTIVE,
        "activebackground": UI_BORDER,
        "troughcolor": UI_BACKGROUND,
        "highlightbackground": UI_BACKGROUND,
        "highlightcolor": UI_BACKGROUND,
    }

    # endregion

    # region Helpers

    @staticmethod
    def bind_scroll(widget: tk.Misc, target_canvas: tk.Canvas):
        widget.bind(
            "<MouseWheel>",
            lambda event: target_canvas.yview_scroll(
                -int(event.delta / abs(event.delta)), "units"
            ),
        )
        widget.bind(
            "<Button-4>",
            lambda _: target_canvas.yview_scroll(
                -1, "units"
            ),
        )
        widget.bind(
            "<Button-5>",
            lambda _: target_canvas.yview_scroll(
                1, "units"
            ),
        )

        for child in widget.winfo_children():
            UI.bind_scroll(child, target_canvas)

    # endregion


# endregion


ui = UI()

try:

    set_initial_camera_states()

    ui.run()

except KeyboardInterrupt:
    pass
except Exception as e:
    if DEBUG:
        traceback.print_exc()
    messagebox.showerror(
        title=WINDOW_TITLE,
        message="An error occurred.",
        detail=f"{type(e).__name__}: {e}",
    )
    raise


config.save()
