# RAW capture and Lightroom export integration

This is a manual setup guide, not a Lightroom plugin bundled with P-Booth. Test with your exact Lightroom Classic version and Canon EOS 1200D after exams.

## Route A: Canon EOS Utility + Lightroom Classic (works around native tether support)

1. Connect your Canon with its data cable and a tested USB extension. Turn the camera on, shoot RAW (CR2), and configure EOS Utility remote shooting to transfer captures to a dedicated RAW folder such as C:/Hackathon/RawDrop. Keep a backup on the camera/card if your capture settings support it.
2. Lightroom Classic: File > Auto Import > Auto Import Settings. Set the empty RawDrop as the watched folder and a **different** folder (C:/Hackathon/RawCatalog) as destination. Auto Import moves incoming files, so avoid using a folder of original archives. Under Develop Settings pick your own Hackathon Portrait preset. Enable Auto Import.
3. Shoot a test image, verify it arrives, and check focus/exposure/skin tones. Make a base preset under consistent lighting (white balance, tone, lens corrections, colour grading). Avoid heavy AI masks or aggressive fixed exposure corrections until tested for diverse faces.

## Route B: Native Lightroom tethered capture

Adobe's current compatibility table lists native EOS 1200D support from Lightroom Classic 16.0. Check your installed version and the current official table before relying on it. Close EOS Utility if using native tethering; avoid competing apps trying to claim the camera.

File > Tethered Capture > Start Tethered Capture. Set a distinct RAW session destination and choose the saved Develop preset on the tether bar. Shoot and check each preview. If Lightroom does not recognise your camera use Route A.

## Export the actual edited pixels

RAW files and Lightroom catalog adjustments are not a rendered JPEG; P-Booth must watch the **export destination**, not RAW files or XMP sidecars.

### Recommended first rehearsal: one deliberate export

1. In Lightroom select approved images. File > Export.
2. Choose Export To Hard Drive, specific folder C:/Hackathon/Exports (the inbox configured in config.toml). Do not create a subfolder; the watcher scans the root only.
3. Set JPEG, sRGB, quality 90–100, no image resizing (full resolution), unique names, no watermark. Consider stripping location metadata since clean files retain the exported JPEG unchanged.
4. Save preset Hackathon Delivery and perform one export.
5. Subsequent batches can use Ctrl+Alt+Shift+E (Windows) / Cmd+Option+Shift+E (macOS), Export with Previous, after the manually configured export. Check the previous settings haven't changed.
6. Wait for the export queue to complete, and finish the P-Booth session once the expected count matches. A deliberate export avoids sharing test shots, blinks or unfinished edits.

### Optional true auto-export (test before using)

Investigate [Jeffrey Friedl's Folder Watch plugin](https://regex.info/blog/lightroom-goodies/folder-watch), which can import files, apply presets and trigger Publish services on new imports, including captures added via Lightroom tethering if its special tether support option is enabled. It is donationware; check the current licensing/compatibility. Use only a dedicated event catalog, RAW folder and local publish service. The plugin documentation describes local Folder Publisher/Collection Publisher options. Keep the publish output scoped to a disposable staging folder, and test how its publish tracking behaves when P-Booth moves JPEGs to its archive. Do not let it republish previously processed shots indefinitely.
 
Another option to investigate is [Lightroom Auto Export](https://github.com/jankuca/lightroom-auto-export-plugin), with an option to export flagged/picked photos only. Review the code and test on an isolated catalog before enabling; it is a third-party plugin, not verified with this project or your version of Lightroom. Do not permit it to scan or export your entire personal library.

If using a plugin that exports immediately, preset changes made after export may not be present in delivered images. Use a flagged/approved workflow or manual export if quality control is needed. Never publish directly to the public gallery; the operator must close the correct session first. Check that no old Lightroom jobs remain queued before starting another team.

## Official references

- [Adobe tether compatibility](https://helpx.adobe.com/lightroom-classic/desktop/kb/tethered-camera-support.html)
- [Adobe tethered capture instructions](https://helpx.adobe.com/lightroom-classic/desktop/import-photos/import-photos-tethered-camera.html)
- [Adobe Auto Import](https://helpx.adobe.com/lightroom-classic/desktop/import-photos/import-photos-automatically.html)
- [Adobe export options and presets](https://helpx.adobe.com/lightroom-classic/desktop/export-photos/export-presets-settings-plug-ins.html)
- [Canon EOS 1200D remote shooting](https://in.canon/en/support/8202023400)

## Physical rehearsal checklist

[ ] Transfer 20 RAW captures without cable disconnects.
[ ] Confirm preset is visibly applied to exported JPEGs.
[ ] Confirm every export reaches the correct team session and no stale JPEGs remain.
[ ] Verify two phones can scan and download concurrently without internet.
[ ] Measure end-to-end processing latency, check battery life and spare storage.
[ ] Test Lightroom/server restart, disconnect/reconnect, and the one-click export fallback.
