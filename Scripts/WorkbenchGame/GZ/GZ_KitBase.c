#ifdef WORKBENCH
//! What the kits of the GZ tool (canal, tunnel, dirt wall) are made from: the events of a World Editor tool and the
//! editor API, handed in by GZ_Tool. A kit is not a tool of its own, so it is not listed in the tool bar.
class GZ_KitBase : Managed
{
	// The key strip at the top left. Its layout counts in units that Windows scales (150 %: one unit is 1.5 pixels), and the
	// font grows along: a letter of size 12 is 7.3 units wide on every screen. In a screenshot at 150 % that is 11 pixels.
	protected static const float STRIP_CHAR_W = 7.3;
	protected static const float STRIP_PAD = 2;		// between a key and what it does
	protected static const float STRIP_GAP = 7;		// between two entries

	//------------------------------------------------------------------------------------------------
	//! How far to the right the strip goes before it wraps. The window's width comes in pixels, the layout is in scaled units,
	//! and the scale cannot be read: half of it fits on screens up to 200 %
	protected float StripLimit()
	{
		return Math.Max(m_API.GetScreenWidth() * 0.5, 500);
	}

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
