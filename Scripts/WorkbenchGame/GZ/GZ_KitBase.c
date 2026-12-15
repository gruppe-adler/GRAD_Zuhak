#ifdef WORKBENCH
//! What the kits of the GZ tool (canal, tunnel, dirt wall) are made from: the events of a World Editor tool and the
//! editor API, handed in by GZ_Tool. A kit is not a tool of its own, so it is not listed in the tool bar.
class GZ_KitBase : Managed
{
	WorldEditorAPI m_API;

	void OnActivate() {}
	void OnDeActivate() {}
	void OnBeforeUnloadWorld() {}
	void OnLeaveEvent() {}
	void OnMouseMoveEvent(float x, float y) {}
	void OnMousePressEvent(float x, float y, WETMouseButtonFlag buttons) {}
	void OnMouseReleaseEvent(float x, float y, WETMouseButtonFlag buttons) {}
	void OnKeyPressEvent(KeyCode key, bool isAutoRepeat) {}

	static bool GetModifierKeyState(ModifierKey key)
	{
		return WorldEditorTool.GetModifierKeyState(key);
	}
}
#endif
