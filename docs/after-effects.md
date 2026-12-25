# How FrameDeck differs from After Effects

[Русский](after-effects.ru.md) · [Guide](../README.md)

Cinema 4D is built differently, so some familiar things behave in another way. Checked in Cinema 4D 2027.0.0 on Windows.

## Works differently

| In After Effects | In FrameDeck |
|---|---|
| Layer order decides what is on top | Order changes only the list and the hierarchy. The camera and depth decide what is in front |
| Every layer has In and Out points | The bar is the visibility of the object. Trimming sets visibility keys for the editor and the renderer. A hidden object may still take part in calculations |
| A layer moves with everything in it | The keys of the object and its tags move. Children, simulations, sound and materials stay |
| Split Layer | The object is duplicated with its children, and visibility is divided at the current frame. The scene may get heavier |
| Anchor Point | `A` shows Frozen Position if it has keys. It does not move the axis of the geometry |
| Rotation and Scale | Angles go in H, P, B order, scale is in percent. When the parent changes, values are recalculated for the current frame, so the path on other frames may change |
| Opacity | `T` controls Visibility in the Display Tag. Values in between depend on the render engine |
| Solo | Solo temporarily hides the other objects. Turn it off before you save |
| Lock and Shy | Work only inside the panel |
| Label colors | Two modes: Cinema 4D layers, or labels in the After Effects palette |
| Easy Ease | Flat handles, one third of the interval long. In Cinema 4D the left key controls the segment between two keys |
| Speed Graph | Shows the signed speed of each axis. Handles are edited in the value graph |
| Work Area and preview | `B` and `N` set the Cinema 4D preview range, `Space` starts its playback |

## Not available

- Audio waveforms and sound controls.
- Blending modes, track mattes, adjustment layers, masks and effects.
- Nested compositions, time remapping and frame blending. Time Stretch changes the timing of selected keys.
- After Effects expressions and scripts.
- Roving keyframes, the Keyframe Velocity window and separated dimensions in the property list.
- Layer markers. All markers belong to the scene.
- Copying keys between After Effects and Cinema 4D.

## Small print

- **Add Animated Property…** offers numeric properties. Checkboxes, colors, lists and links are not supported.
- Time is counted in whole frames, without drop-frame.
- Edit looped or duplicated visibility tracks in the Cinema 4D Timeline.
- Cinema 4D or Windows may take over some shortcuts.
- Long names of neighboring markers can overlap.
