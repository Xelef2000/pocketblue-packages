/* Exercise the actual Wayland tool update path without a display or input seat. */
#include "config.h"
#include "clutter/clutter.h"
#include "clutter/clutter-event-private.h"
#include "wayland/meta-wayland-tablet-tool.h"

static void
proximity_out_without_tablet (void)
{
  ClutterInputDevice *device = g_object_new (CLUTTER_TYPE_INPUT_DEVICE, NULL);
  GTypeQuery query;
  GType concrete_tool_type;
  ClutterInputDeviceTool *device_tool;

  g_type_query (CLUTTER_TYPE_INPUT_DEVICE_TOOL, &query);
  concrete_tool_type = g_type_register_static_simple (CLUTTER_TYPE_INPUT_DEVICE_TOOL,
                                                      "TestTabletTool",
                                                      query.class_size, NULL,
                                                      query.instance_size, NULL, 0);
  device_tool = g_object_new (concrete_tool_type, NULL);
  MetaWaylandTabletTool *tool = meta_wayland_tablet_tool_new (NULL, device_tool);
  ClutterEvent *event = clutter_event_proximity_new (CLUTTER_PROXIMITY_OUT,
                                                    CLUTTER_EVENT_NONE, 1,
                                                    device, device_tool);

  g_assert_nonnull (event);
  meta_wayland_tablet_tool_update (tool, event);
  /* Cleanup must also tolerate another out after the first one. */
  meta_wayland_tablet_tool_update (tool, event);
  clutter_event_free (event);
  meta_wayland_tablet_tool_free (tool);
  g_object_unref (device_tool);
  g_object_unref (device);
}

int
main (int argc, char **argv)
{
  g_test_init (&argc, &argv, NULL);
  g_test_add_func ("/wayland/tablet/proximity-out-without-tablet",
                   proximity_out_without_tablet);
  return g_test_run ();
}
