#ifdef WORKBENCH
//! A small retained panel UI over DebugTextScreenSpace, for the V2 strip of the placement tools.
//!
//! Every redraw runs in three steps:
//!  1. a measure pass: the same Add* calls as the real pass, but drawing nothing, only walking the
//!     layout, so the panel knows how tall it is this frame;
//!  2. the plate: full-width bars of space characters, one bar every ~19 px from the panel's top
//!     to its measured bottom. A bar of spaces with a background colour renders as a filled
//!     rectangle, and the stack of them merges into the one dark plate the concept mockup had
//!     behind everything. The plate pool is created before any content pool, and Workbench draws
//!     these texts in creation order, so the plate renders behind the chips (which sit on top of
//!     it like the mockup's chips sit on the panel).
//!  3. the content pass: the chips themselves.
//!
//! The chips are retained (a pool per background colour, updated in place with SetText /
//! SetPosition / SetTextColor, hidden with an empty text when a redraw needs fewer of them).
//! The background colour of a DebugTextScreenSpace is fixed at creation (no setter is documented),
//! which is why the pools are per colour. A redraw therefore does no native object churn, and the
//! chip set is stable after the first few frames.
//!
//! The colours follow the approved concept mockup: a dark plate, chips a shade lighter than the
//! plate, the selected choice solid blue-deep, keycaps lighter again with grey-blue key text,
//! warnings amber, zone labels plain cyan text with no chip behind them.

//------------------------------------------------------------------------------------------------
//! One screen-space chip: created once, updated in place
class GZ_Chip
{
	protected ref DebugTextScreenSpace m_Text;

	//------------------------------------------------------------------------------------------------
	void GZ_Chip(BaseWorld world, float x, float y, float size, int background)
	{
		m_Text = DebugTextScreenSpace.Create(world, "", DebugTextFlags.FACE_CAMERA, x, y, size, 0xFFFFFFFF, background);
	}

	//------------------------------------------------------------------------------------------------
	void Show(float x, float y, string label, int colour)
	{
		m_Text.SetPosition(x, y);
		m_Text.SetText(label);
		m_Text.SetTextColor(colour);
	}
}

//------------------------------------------------------------------------------------------------
//! The chips of one background colour, reused across redraws and never recreated
class GZ_ChipPool
{
	BaseWorld m_World;
	float m_fSize;
	int m_iBackground;
	protected ref array<ref GZ_Chip> m_aChips = {};
	protected int m_iNext;

	//------------------------------------------------------------------------------------------------
	void GZ_ChipPool(BaseWorld world, float size, int background)
	{
		m_World = world;
		m_fSize = size;
		m_iBackground = background;
	}

	//------------------------------------------------------------------------------------------------
	GZ_Chip Get()
	{
		if (m_iNext < m_aChips.Count())
		{
			GZ_Chip chip = m_aChips[m_iNext];
			m_iNext++;
			return chip;
		}

		GZ_Chip fresh = new GZ_Chip(m_World, 0, 0, m_fSize, m_iBackground);
		m_aChips.Insert(fresh);
		m_iNext++;
		return fresh;
	}

	//------------------------------------------------------------------------------------------------
	void BeginFrame()
	{
		m_iNext = 0;
	}

	//------------------------------------------------------------------------------------------------
	void EndFrame()
	{
		// Unused chips are destroyed, not blanked: in Workbench a debug text with an empty string
		// can still draw its background box, which left empty grey rectangles on the panel.
		// The old tool deleted and recreated its rows every redraw, so this is no heavier.
		while (m_aChips.Count() > m_iNext)
			m_aChips.Remove(m_aChips.Count() - 1);
	}
}

//------------------------------------------------------------------------------------------------
//! One anchored, fixed-width panel of chips on a dark plate
class GZ_Panel
{
	//! the concept's panel plate: rgba(13,15,21,.9)
	static const int COL_PLATE = 0xE60D0F15;
	//! the concept's status bar, a shade darker than the chips
	static const int COL_STATUS_BG = 0xFF161B26;
	static const int COL_TEXT = 0xFFFFFFFF;
	static const int COL_TEXT_SOFT = 0xFFD7DEE8;
	//! the concept's --txt-dim: dimmed choices stay readable on the plate, not black on black
	static const int COL_TEXT_DIM = 0xFF8B93A3;
	static const int COL_ZONE = 0xFF9FD0FF;
	//! the concept's kbd colour: key text grey-blue, its chip lighter than a label chip
	static const int COL_KEY_TEXT = 0xFFAAB3C2;
	static const int COL_KEY_BG = 0xFF2E3542;
	static const int COL_KEY_DIM_BG = 0xFF232936;
	//! a chip: a shade lighter than the plate, the concept's rgba(255,255,255,.06) tone
	static const int COL_LABEL_BG = 0xFF222733;
	static const int COL_LABEL_DIM_BG = 0xFF1B2029;
	static const int COL_ACCENT_BG = 0xFF2F6FDE;
	//! the concept's chip.active: the selected choice is solid blue-deep with white text
	static const int COL_ACCENT_DEEP = 0xFF1F4FA3;
	static const int COL_SOFT_BG = 0xFF222733;
	static const int COL_WARN_BG = 0xE6A8752B;
	static const int COL_WARN_TEXT = 0xFFF4D9B0;
	static const int COL_NONE = 0x00000000;

	protected static const float CHAR_PAD = 4.0;
	//! the plate bars overlap a little so no seams show between them
	protected static const float PLATE_STEP = 19.0;

	protected BaseWorld m_World;
	protected float m_fX;
	protected float m_fY;
	protected float m_fW;
	protected float m_fSize;
	protected float m_fCharW;
	protected float m_fRowH;
	protected float m_fGap;
	protected float m_fCursorX;
	protected float m_fCursorY;
	protected bool m_bRowEmpty;
	protected bool m_bMeasure;
	protected ref array<ref GZ_ChipPool> m_aPools = {};

	//------------------------------------------------------------------------------------------------
	void GZ_Panel(BaseWorld world, float x, float y, float w, float size)
	{
		m_World = world;
		m_fX = x;
		m_fY = y;
		m_fW = w;
		m_fSize = size;

		// measured in the engine: the debug font advances ~12.3 px/char at size 13, letter-spaced
		m_fCharW = 12.0 * size / 13.0;

		// chip boxes render up to ~21 px tall at size 12; rows get air above that for the plate to show
		m_fRowH = size * 2.0 + 6.0;
		m_fGap = 6.0;
	}

	//------------------------------------------------------------------------------------------------
	protected GZ_ChipPool Pool(int background)
	{
		foreach (GZ_ChipPool pool : m_aPools)
		{
			if (pool.m_iBackground == background)
				return pool;
		}

		GZ_ChipPool fresh = new GZ_ChipPool(m_World, m_fSize, background);
		m_aPools.Insert(fresh);
		return fresh;
	}

	//------------------------------------------------------------------------------------------------
	float WidthOf(string text)
	{
		return text.Length() * m_fCharW + CHAR_PAD;
	}

	//------------------------------------------------------------------------------------------------
	protected void HomeCursor()
	{
		m_fCursorX = m_fX;
		m_fCursorY = m_fY;
		m_bRowEmpty = true;
	}

	//------------------------------------------------------------------------------------------------
	//! Starts a redraw: cursor home, every pool's free list back to the start
	void BeginFrame()
	{
		HomeCursor();
		foreach (GZ_ChipPool pool : m_aPools)
			pool.BeginFrame();
	}

	//------------------------------------------------------------------------------------------------
	//! Starts the measure pass: the same layout calls, drawing nothing, to learn the panel's height
	void StartMeasure()
	{
		m_bMeasure = true;
		HomeCursor();
	}

	//------------------------------------------------------------------------------------------------
	//! The plate: one dark rectangle behind the whole panel, drawn before the content chips.
	//! Must be called after the measure pass and before the content pass. The plate pool is the
	//! first pool ever created, so the plate renders behind every chip.
	void DrawPlate()
	{
		m_bMeasure = false;

		float bottom = m_fCursorY + m_fRowH;
		int chars = (int)(m_fW / m_fCharW);

		string blank = "";
		while (blank.Length() < chars)
			blank += " ";

		GZ_ChipPool pool = Pool(COL_PLATE);
		int steps = (int)((bottom - m_fY) / PLATE_STEP);
		for (int i = 0; i <= steps; i++)
		{
			float y = m_fY + i * PLATE_STEP;
			GZ_Chip chip = pool.Get();
			chip.Show(m_fX, y, blank, 0xFFFFFFFF);
		}

		HomeCursor();
	}

	//------------------------------------------------------------------------------------------------
	//! The next row. groupGap adds extra room above it, to separate the zones of the panel
	void NewRow(float groupGap = 0)
	{
		m_fCursorX = m_fX;
		m_fCursorY += m_fRowH + groupGap;
		m_bRowEmpty = true;
	}

	//------------------------------------------------------------------------------------------------
	void AddGap(float px)
	{
		m_fCursorX += px;
	}

	//------------------------------------------------------------------------------------------------
	//! A padded text chip with a background; wraps to a new row inside the panel width
	void AddChip(string text, int colour, int background)
	{
		string padded = " " + text + " ";
		float w = WidthOf(padded);
		if (!m_bRowEmpty && m_fCursorX + w > m_fX + m_fW)
			NewRow();

		if (!m_bMeasure)
		{
			GZ_Chip chip = Pool(background).Get();
			chip.Show(m_fCursorX, m_fCursorY, padded, colour);
		}

		m_fCursorX += w + m_fGap;
		m_bRowEmpty = false;
	}

	//------------------------------------------------------------------------------------------------
	//! A pill, one of the choices of a row. state: 0 works now, 1 dim, 2 the current choice
	void AddPill(string text, int state)
	{
		int colour = COL_TEXT_SOFT;
		int background = COL_SOFT_BG;
		if (state == 1)
		{
			colour = COL_TEXT_DIM;
			background = COL_LABEL_DIM_BG;
		}
		else if (state == 2)
		{
			colour = COL_TEXT;
			background = COL_ACCENT_DEEP;
		}

		AddChip(text, colour, background);
	}

	//------------------------------------------------------------------------------------------------
	//! A key and what it does, like a keycap with a label. state: 0 works now, 1 can't here (dim), 2 active (blue)
	void AddKeyCap(string key, string label, int state)
	{
		int keyColour = COL_KEY_TEXT;
		int keyBackground = COL_KEY_BG;
		int labelColour = COL_TEXT_SOFT;
		int labelBackground = COL_LABEL_BG;
		if (state == 1)
		{
			keyColour = COL_TEXT_DIM;
			keyBackground = COL_KEY_DIM_BG;
			labelColour = COL_TEXT_DIM;
			labelBackground = COL_LABEL_DIM_BG;
		}
		else if (state == 2)
		{
			keyColour = COL_TEXT;
			keyBackground = COL_ACCENT_BG;
			labelColour = COL_TEXT;
			labelBackground = COL_ACCENT_DEEP;
		}

		AddChip(key, keyColour, keyBackground);
		if (label != "")
			AddChip(label, labelColour, labelBackground);
	}

	//------------------------------------------------------------------------------------------------
	//! A full-width bar of one background, the status line: the text padded with spaces to the panel
	//! width, cut with an ellipsis when the status text is longer than the bar
	void AddBar(string text, int colour, int background)
	{
		if (!m_bRowEmpty)
			NewRow();

		int chars = (int)((m_fW - CHAR_PAD) / m_fCharW);

		string padded = " " + text;
		if (padded.Length() > chars)
		{
			padded = padded.Substring(0, chars - 3);
			padded += "...";
		}

		while (padded.Length() < chars)
			padded += " ";

		if (!m_bMeasure)
		{
			GZ_Chip chip = Pool(background).Get();
			chip.Show(m_fX, m_fCursorY, padded, colour);
		}

		NewRow();
	}

	//------------------------------------------------------------------------------------------------
	//! Ends a redraw: every chip not taken this frame goes blank
	void EndFrame()
	{
		foreach (GZ_ChipPool pool : m_aPools)
			pool.EndFrame();
	}
}
#endif
