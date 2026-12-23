#ifdef WORKBENCH
//! The tunnel kit with the panel UI (V2), built on GZ_Panel.
//!
//! Everything but the drawing is the old tool's: GZ_TunnelSnapToolV2 only replaces the strip.
//! - DrawMenu() renders the redesigned panel in three steps: a measure pass that walks the layout
//!   without drawing (so the panel knows its height), the plate (one dark rectangle behind the
//!   whole panel, like the concept mockup), then the content pass with the chips: a status bar
//!   (the text the old tool wrote to its single HUD line, amber when it is a warning), then the
//!   zones TYPE, PIECE (or STEER), TUNE and ACT, each as a row of chips that wrap inside the
//!   fixed panel width instead of the screen width.
//! - SetHud() no longer writes the old HUD line: the text becomes the panel's status bar.
//! - The chips are retained (a pool per background colour, updated in place), so a redraw creates
//!   no new DebugTextScreenSpace; unused chips go blank instead of lingering.
//!
//! The type row always shows every type as a tab with its count (dim when nothing of it fits),
//! not only while Up / Down is held, so the navigation state is visible all the time.
class GZ_TunnelSnapToolV2 : GZ_TunnelSnapTool
{
	protected static const float PANEL_X = 20;
	protected static const float PANEL_Y = 88;
	protected static const float PANEL_W = 470;
	protected static const float PANEL_SIZE = 12;
	protected static const float GROUP_GAP = 12;

	protected ref GZ_Panel m_Panel;
	protected string m_sStatus = "";

	//------------------------------------------------------------------------------------------------
	override protected void SetHud(string text)
	{
		m_sStatus = text;
		DrawMenu();
	}

	//------------------------------------------------------------------------------------------------
	override protected void DrawMenu()
	{
		BaseWorld world = m_API.GetWorld();
		if (!world)
			return;

		if (!m_Panel)
			m_Panel = new GZ_Panel(world, PANEL_X, PANEL_Y, PANEL_W, PANEL_SIZE);

		m_Panel.BeginFrame();

		// the measure pass: the same layout, no chips, so DrawPlate knows how tall the panel is
		m_Panel.StartMeasure();
		DrawContent();

		// the plate: the dark rectangle behind everything, created before any content chip
		m_Panel.DrawPlate();

		// the content pass: the chips themselves
		DrawContent();

		m_Panel.EndFrame();
	}

	//------------------------------------------------------------------------------------------------
	//! One redraw of the panel's content: the status bar, then the zones. Runs twice per redraw,
	//! once to measure and once to show; it must not keep state between the two runs.
	protected void DrawContent()
	{
		int ends = m_aFrontier.Count();

		// status bar: amber when it is a warning, the panel's neutral tone otherwise
		if (!m_sStatus.IsEmpty())
		{
			int background = GZ_Panel.COL_STATUS_BG;
			int colour = GZ_Panel.COL_TEXT_SOFT;
			if (m_sStatus.Contains("WARNING"))
			{
				background = GZ_Panel.COL_WARN_BG;
				colour = GZ_Panel.COL_WARN_TEXT;
			}

			m_Panel.AddBar(m_sStatus, colour, background);
		}

		if (!m_bMenuOpen)
		{
			DrawClosedKeys(ends);
			return;
		}

		GZ_Asset chosen = m_aAssets[m_iAsset];
		GZ_MenuEntry current = SelectedEntry();
		int move = 0;
		if (current)
			move = current.m_iMove;

		bool normal = chosen.m_iGroup == 0 && current != null && current.m_bSteer;

		// the pieces of the chosen type, and where the chosen one is among them
		array<int> members = {};
		int at = 0;
		foreach (int i, GZ_Asset asset : m_aAssets)
		{
			if (asset.m_iGroup != chosen.m_iGroup)
				continue;

			if (i == m_iAsset)
				at = members.Count();

			members.Insert(i);
		}

		// TYPE: every type as a tab with its count, dim when nothing of it fits, blue for the chosen one
		m_Panel.AddChip("TYPE Up/Dn", GZ_Panel.COL_ZONE, GZ_Panel.COL_NONE);
		for (int g = 0; g < GROUP_COUNT; g++)
		{
			int pieces = KindPieces(g);
			string name = GroupShort(g) + " " + pieces.ToString();
			if (g == chosen.m_iGroup)
				m_Panel.AddPill(name, 2);
			else if (pieces == 0)
				m_Panel.AddPill(name, 1);
			else
				m_Panel.AddPill(name, 0);
		}

		// PIECE (or STEER): a window of cards round the chosen one, with where the chosen one is
		m_Panel.NewRow(GROUP_GAP);
		if (normal)
		{
			array<int> ladderAssets = {};
			array<int> ladderSides = {};
			int here = SteerLadder(ladderAssets, ladderSides);
			m_Panel.AddChip("STEER Left/Right", GZ_Panel.COL_ZONE, GZ_Panel.COL_NONE);

			int from = here - 2;
			if (from < 0)
				from = 0;

			int to = from + 4;
			if (to > ladderAssets.Count() - 1)
				to = ladderAssets.Count() - 1;

			from = to - 4;
			if (from < 0)
				from = 0;

			if (from > 0)
				m_Panel.AddChip("...", GZ_Panel.COL_TEXT_DIM, GZ_Panel.COL_NONE);

			for (int l = from; l <= to; l++)
			{
				GZ_Asset step = m_aAssets[ladderAssets[l]];
				GZ_MenuEntry stepSide = step.m_aSides[ladderSides[l]];
				int stepState = 0;
				if (l == here)
					stepState = 2;

				m_Panel.AddPill(ShortName(step.m_sName) + " " + TurnLabel(stepSide.m_fTurn), stepState);
			}

			if (to < ladderAssets.Count() - 1)
				m_Panel.AddChip("...", GZ_Panel.COL_TEXT_DIM, GZ_Panel.COL_NONE);
		}
		else
		{
			m_Panel.AddChip("PIECE Left/Right", GZ_Panel.COL_ZONE, GZ_Panel.COL_NONE);

			int pFrom = at - 1;
			if (pFrom < 0)
				pFrom = 0;

			int pTo = pFrom + 2;
			if (pTo > members.Count() - 1)
				pTo = members.Count() - 1;

			pFrom = pTo - 2;
			if (pFrom < 0)
				pFrom = 0;

			if (pFrom > 0)
				m_Panel.AddChip("...", GZ_Panel.COL_TEXT_DIM, GZ_Panel.COL_NONE);

			for (int m = pFrom; m <= pTo; m++)
			{
				GZ_Asset item = m_aAssets[members[m]];
				int itemState = 0;
				if (members[m] == m_iAsset)
					itemState = 2;

				m_Panel.AddPill(ShortName(item.m_sName) + " " + item.m_sGlyph + " x" + item.m_iPlaced.ToString(), itemState);
			}

			if (pTo < members.Count() - 1)
				m_Panel.AddChip("...", GZ_Panel.COL_TEXT_DIM, GZ_Panel.COL_NONE);

			int atShown = at + 1;
			m_Panel.AddChip(atShown.ToString() + "/" + members.Count().ToString(), GZ_Panel.COL_TEXT_SOFT, GZ_Panel.COL_SOFT_BG);
			m_Panel.AddKeyCap("PgUp/PgDn", "jump", AvailState(members.Count() > 1));
		}

		// TUNE: stance, side, up / down
		m_Panel.NewRow(GROUP_GAP);
		m_Panel.AddChip("TUNE", GZ_Panel.COL_ZONE, GZ_Panel.COL_NONE);
		int walkers = StanceCount(0);
		int crouchers = StanceCount(1);
		int pronePieces = StanceCount(2);

		int stanceWalk = AvailState(walkers > 0);
		if (walkers > 0 && move == 0)
			stanceWalk = 2;

		int stanceCrouch = AvailState(crouchers > 0);
		if (crouchers > 0 && move == 1)
			stanceCrouch = 2;

		int stanceProne = AvailState(pronePieces > 0);
		if (pronePieces > 0 && move == 2)
			stanceProne = 2;

		m_Panel.AddKeyCap("1", "walk " + walkers.ToString(), stanceWalk);
		m_Panel.AddKeyCap("2", "crouch " + crouchers.ToString(), stanceCrouch);
		m_Panel.AddKeyCap("3", "prone " + pronePieces.ToString(), stanceProne);

		int sides = chosen.m_aSides.Count();
		int sideShown = m_iSide + 1;
		m_Panel.AddKeyCap("V", "side " + sideShown.ToString() + "/" + sides.ToString(), AvailState(sides > 1));
		m_Panel.AddKeyCap("+ / -", "up / down", 0);

		// ACT: place, remove, jump, path, close
		m_Panel.NewRow(GROUP_GAP);
		m_Panel.AddChip("ACT", GZ_Panel.COL_ZONE, GZ_Panel.COL_NONE);
		m_Panel.AddKeyCap("Space", "place", AvailState(current != null));
		m_Panel.AddKeyCap("Backspace", "remove selected", 0);

		m_Panel.AddKeyCap("N/B", "other open end " + ends.ToString(), AvailState(ends > 1));

		string overlaps = "shown";
		if (m_bHideOverlaps)
			overlaps = "hidden";

		m_Panel.AddKeyCap("O", "overlaps " + overlaps, 0);
		m_Panel.AddKeyCap("Drag / Shift+Click", "path to another opening", AvailState(ends > 1));
		m_Panel.AddKeyCap("Esc", "close", 0);
	}

	//------------------------------------------------------------------------------------------------
	//! The one row of keys while no menu is open (placing mode or move mode)
	protected void DrawClosedKeys(int ends)
	{
		m_Panel.AddChip("GZ TUNNEL", GZ_Panel.COL_TEXT_SOFT, GZ_Panel.COL_SOFT_BG);
		if (m_bMenuMode)
		{
			m_Panel.AddKeyCap("N", "first open end (" + ends.ToString() + " free)", AvailState(ends > 0));
			m_Panel.AddKeyCap("Click", "an open end", AvailState(ends > 0));
			m_Panel.AddKeyCap("Drag / Shift+Click", "opening to opening: path", AvailState(ends > 1));
			if (!m_aPathMade.IsEmpty())
				m_Panel.AddKeyCap("Space", "another path", 2);

			m_Panel.AddKeyCap("Backspace", "remove selected piece", 0);
			m_Panel.AddKeyCap("M", "move a placed piece", 0);
		}
		else
		{
			m_Panel.AddKeyCap("Click", "the opening of the piece to move, then the opening it joins", 0);
			m_Panel.AddKeyCap("M", "back to placing", 0);
		}

		m_Panel.AddKeyCap("Esc", "clear", 0);
	}

	//------------------------------------------------------------------------------------------------
	override void OnActivate()
	{
		super.OnActivate();
		m_Panel = null;
		m_sStatus = "";
	}

	//------------------------------------------------------------------------------------------------
	override void OnDeActivate()
	{
		super.OnDeActivate();
		m_Panel = null;
	}

	//------------------------------------------------------------------------------------------------
	override void OnBeforeUnloadWorld()
	{
		super.OnBeforeUnloadWorld();
		m_Panel = null;
	}

	//------------------------------------------------------------------------------------------------
	void ~GZ_TunnelSnapToolV2()
	{
		m_Panel = null;
	}
}
#endif
