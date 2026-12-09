# Writing a PrintX driver

A driver teaches PrintX how to talk to one family of printers. It is one Python class.

```python
from printx.drivers.base import PrinterCaps, PrinterDriver, PrinterInfo, PrinterStatus, PrintOptions

class MyDriver(PrinterDriver):
    id = "mybrand"                    # unique
    title = "My Brand (USB)"

    async def scan(self, timeout=6.0): ...        # -> [PrinterInfo(driver=self.id, id="...", name="...")]
    def caps(self, info): ...                     # -> PrinterCaps(dpi=203, head_px=384, width_mm=48)
    async def connect(self, info, on_disconnect=None): ...   # -> PrinterStatus
    async def status(self): ...                   # -> PrinterStatus(connected=True, battery=87)
    def prepare(self, img, caps, opts): ...       # optional: PIL image -> what print() needs
    async def print(self, images, opts, progress=None): ...  # images: list of prepared PIL images

DRIVERS = [MyDriver]
```

* All methods that talk to hardware are `async` and run on PrintX's own asyncio loop (the UI never blocks).
* `PrinterStatus.battery` is a percentage, or `None` if the printer cannot report it. Printers that only
  report coarse steps (like Niimbot's 1-4) set `battery_steps=(level, max)` too.
* `images` are `PIL.Image` objects in the **visual** orientation of the label (what the user sees in the
  editor), rendered at `caps.dpi`. `prepare()` converts one to the printer's native format (rotation,
  1-bit conversion, ...). The default only applies the "Rotate 180°" option.
* Raise `PrinterError("message")` for errors that should be shown to the user.
* Set `PrinterCaps(experimental=True)` for models you could not test on real hardware.

## Installing a driver

* **Single file:** copy it to `~/.printx/drivers/` (Windows: `C:\Users\<you>\.printx\drivers\`).
  See `examples/example_driver.py`.
* **Package:** expose an entry point in the group `printx.drivers`:

  ```toml
  [project.entry-points."printx.drivers"]
  mybrand = "my_package.driver:DRIVERS"
  ```

Driver load problems are shown under *Help → About*.

## Testing

`PrinterService` (in `printx/service.py`) has no GUI dependency, so you can test a driver without the UI:

```python
svc = PrinterService()
info = svc.scan(driver_ids=["mybrand"]).result()[0]
svc.connect(info).result()
svc.print_images([pil_image], PrintOptions()).result()
```
