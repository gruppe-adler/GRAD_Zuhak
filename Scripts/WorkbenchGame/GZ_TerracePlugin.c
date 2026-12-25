#ifdef WORKBENCH
//! Puts the terrace houses (Prefabs/Structures/TerraceHouses) together. They stand on a grid: side by side wall to wall (A, D and G 10 m,
//! B and F 12 m, C and H 8 m, E 6 m), the next row 6.4 m further back and 3.4 m higher, so that the roof of one row is the yard of the next.
//!
//! Snap (Ctrl+Shift+H): put the pieces roughly where they belong and select them. The first selected house stays, the others go to the
//! nearest free place of the grid: beside it, in the row above or below, with or without a lane of 2 m between. With one piece selected,
//! the houses around it are the ones that stay. Stairs, low walls and lane stairs go to the places made for them.
//!
//! Build (in the window: Plugins > Terrace Houses): select one house, write down the rows, press Build. The selected house is the first one of the front row.
//!
//! One undo step per run. Nothing is ever deleted; the ground is only looked at, not changed.

//! A house or a loose piece that stands in the world
class GZ_TerracePiece
{
	IEntitySource m_Src;
	string m_sKind;			// A..H, Lane.., Front.., Kerb, Pier, Base
	bool m_bBase;			// stands on its 7.4 m foundation
	bool m_bUpper;
	vector m_vPos;
	vector m_vRight;		// along the front, level
	vector m_vBack;			// into the slope, level
	float m_fAngleY;		// as the editor writes it

	//------------------------------------------------------------------------------------------------
	vector ToWorld(vector local)
	{
		return m_vPos + m_vRight * local[0] + vector.Up * local[1] + m_vBack * local[2];
	}

	//------------------------------------------------------------------------------------------------
	vector ToLocal(vector world)
	{
		vector d = world - m_vPos;
		return Vector(vector.Dot(d, m_vRight), d[1], vector.Dot(d, m_vBack));
	}
}

//! The nearest free place found so far
class GZ_TerraceBest
{
	int m_iMover = -1;
	float m_fDist;
	GZ_TerracePiece m_Anchor;
	vector m_vPos;
}

[WorkbenchPluginAttribute(name: "Terrace Houses", description: "Opens a window: snap the selected terrace houses together on their grid, or build a whole terrace from a line of letters.", wbModules: {"WorldEditor"}, awesomeFontCode: 0xF015)]
class GZ_TerracePlugin : WorldEditorPlugin
{
	protected static const float ROW_UP = 3.4;
	protected static const float ROW_BACK = 6.4;
	protected static const float LANE = 2.0;
	protected static const string FOLDER = "Structures/TerraceHouses/TerraceHouse_";

	[Attribute("12", UIWidgets.EditBox, "Snap: a piece further than this from every free place, metres, stays where it is", category: "Snap")]
	protected float m_fReach;

	[Attribute("A F H / 2 D L G / E L B", UIWidgets.EditBox, "Build: the rows from the front to the back, divided by /. A to H = houses, L = a lane with stairs (2 m), a number = that many metres left free. The selected house is the first house of the front row and is not built again", category: "Build")]
	protected string m_sRows;

	[Attribute("1", UIWidgets.CheckBox, "Build: put a stair in front of the front row's houses where it does not block a stable door", category: "Build")]
	protected bool m_bFrontStairs;

	[Attribute("3", UIWidgets.EditBox, "Random rows: how many rows", category: "Random")]
	protected int m_iRandomRows;

	[Attribute("3", UIWidgets.EditBox, "Random rows: houses in each row", category: "Random")]
	protected int m_iRandomHouses;

	//------------------------------------------------------------------------------------------------
	override void Run()
	{
		OpenWindow();
	}

	//------------------------------------------------------------------------------------------------
	override void Configure()
	{
		OpenWindow();
	}

	//------------------------------------------------------------------------------------------------
	protected void OpenWindow()
	{
		Workbench.ScriptDialog("Terrace Houses", "Snap selected (or Ctrl+Shift+H): select houses placed roughly; the first selected stays, the rest go to the grid. One house alone goes to the houses around it.\nBuild: select ONE house, turned the way the front should look, write the rows, press Build.\nWhat was done, and advice about the ground, is in the log console.", this);
	}

	//------------------------------------------------------------------------------------------------
	[ButtonAttribute("Snap selected", true)]
	protected void ButtonSnap()
	{
		WorldEditorAPI api = GetApi();
		if (api)
			Snap(api);
	}

	//------------------------------------------------------------------------------------------------
	[ButtonAttribute("Build")]
	protected void ButtonBuild()
	{
		WorldEditorAPI api = GetApi();
		if (api)
			Build(api, m_sRows);
	}

	//------------------------------------------------------------------------------------------------
	[ButtonAttribute("Build random rows")]
	protected void ButtonRandom()
	{
		WorldEditorAPI api = GetApi();
		if (api)
			Build(api, RandomRows());
	}

	//------------------------------------------------------------------------------------------------
	[ButtonAttribute("Close")]
	protected void ButtonClose()
	{
	}

	//------------------------------------------------------------------------------------------------
	protected WorldEditorAPI GetApi()
	{
		WorldEditor worldEditor = Workbench.GetModule(WorldEditor);
		if (!worldEditor)
			return null;

		return worldEditor.GetApi();
	}

	//------------------------------------------------------------------------------------------------
	protected static ResourceName PrefabOf(string kind)
	{
		switch (kind)
		{
			case "A": return "{252CB8C537AF6AC0}Prefabs/Structures/TerraceHouses/TerraceHouse_A.et";
			case "B": return "{D5A4CD8E622B1B74}Prefabs/Structures/TerraceHouses/TerraceHouse_B.et";
			case "C": return "{B2A0E59A1183B52C}Prefabs/Structures/TerraceHouses/TerraceHouse_C.et";
			case "D": return "{3A2158C7D890D082}Prefabs/Structures/TerraceHouses/TerraceHouse_D.et";
			case "A_Upper": return "{B1F57B6E4EB0561B}Prefabs/Structures/TerraceHouses/TerraceHouse_A_Upper.et";
			case "B_Upper": return "{04A28F67A739C573}Prefabs/Structures/TerraceHouses/TerraceHouse_B_Upper.et";
			case "C_Upper": return "{0C1B4FDCB7254E1E}Prefabs/Structures/TerraceHouses/TerraceHouse_C_Upper.et";
			case "D_Upper": return "{8E95919A0B0C992E}Prefabs/Structures/TerraceHouses/TerraceHouse_D_Upper.et";
			case "E": return "{411E8354AFF50533}Prefabs/Structures/TerraceHouses/TerraceHouse_E.et";
			case "F": return "{8EC20EEE47830607}Prefabs/Structures/TerraceHouses/TerraceHouse_F.et";
			case "G": return "{64ED46B5494813D8}Prefabs/Structures/TerraceHouses/TerraceHouse_G.et";
			case "H": return "{4488AE28C7FB0FF8}Prefabs/Structures/TerraceHouses/TerraceHouse_H.et";
			case "E_Upper": return "{B04E31410CAD6160}Prefabs/Structures/TerraceHouses/TerraceHouse_E_Upper.et";
			case "F_Upper": return "{75DC2946F146AE08}Prefabs/Structures/TerraceHouses/TerraceHouse_F_Upper.et";
			case "G_Upper": return "{312243F8F7D5E3EB}Prefabs/Structures/TerraceHouses/TerraceHouse_G_Upper.et";
			case "H_Upper": return "{D61EC399BD378E7C}Prefabs/Structures/TerraceHouses/TerraceHouse_H_Upper.et";
			case "LaneRest": return "{CAB1A38D06AE96B6}Prefabs/Structures/TerraceHouses/TerraceHouse_LaneRest.et";
			case "LaneGutter": return "{03ABD3D09B75E5E2}Prefabs/Structures/TerraceHouses/TerraceHouse_LaneGutter.et";
			case "FrontCorner": return "{3A6A9A2D67130C46}Prefabs/Structures/TerraceHouses/TerraceHouse_FrontCorner.et";
			case "FrontWide": return "{D7038B6A1FB82BCD}Prefabs/Structures/TerraceHouses/TerraceHouse_FrontWide.et";
			case "Lane": return "{56B663642EFDE0D8}Prefabs/Structures/TerraceHouses/TerraceHouse_Lane.et";
			case "Front": return "{66756E3EB7AF37C2}Prefabs/Structures/TerraceHouses/TerraceHouse_Front.et";
			case "FrontR": return "{DB137A532C6B8C76}Prefabs/Structures/TerraceHouses/TerraceHouse_FrontR.et";
		}

		return ResourceName.Empty;
	}

	//------------------------------------------------------------------------------------------------
	//! Width of a house, 0: not a house
	protected static float WidthOf(string kind)
	{
		switch (kind)
		{
			case "A": return 10;
			case "B": return 12;
			case "C": return 8;
			case "D": return 10;
			case "E": return 6;
			case "F": return 12;
			case "G": return 10;
			case "H": return 8;
		}

		return 0;
	}

	//------------------------------------------------------------------------------------------------
	//! The middle of the front door (F: of the way into the court), along the front
	protected static float DoorOf(string kind)
	{
		switch (kind)
		{
			case "A": return 5;
			case "B": return 6.1;
			case "C": return 6.35;
			case "D": return 3.1;
			case "E": return 1.5;
			case "F": return 6.2;
			case "G": return 4.6;
			case "H": return 5.75;
		}

		return 0;
	}

	//------------------------------------------------------------------------------------------------
	//! Front stairs: how far the middle of the landing is from the stair's origin, 0: not a front stair
	protected static float LandingOf(string stair)
	{
		switch (stair)
		{
			case "Front": return 5.5;
			case "FrontR": return 0.75;
			case "FrontCorner": return 4.0;
			case "FrontWide": return 1.3;
		}

		return 0;
	}

	//------------------------------------------------------------------------------------------------
	//! How much of the front a stair covers, from its origin
	protected static float LengthOf(string stair)
	{
		switch (stair)
		{
			case "FrontCorner": return 4.7;
			case "FrontWide": return 2.6;
		}

		return 6.3;
	}

	//------------------------------------------------------------------------------------------------
	//! One of the three lane stairs
	protected static string RandomLane(notnull RandomGenerator random)
	{
		array<string> lanes = {"Lane", "LaneRest", "LaneGutter"};
		return lanes[random.RandInt(0, 3)];
	}

	//------------------------------------------------------------------------------------------------
	//! The stable door of a house, along its front: nothing may stand there
	protected static void StableDoorOf(string kind, out float from, out float to)
	{
		from = 6.8;
		to = 8.4;
		switch (kind)
		{
			case "B": from = 8.4; to = 10.0; break;
			case "C": from = 4.1; to = 5.4; break;
			case "D": to = 8.0; break;
			case "E": from = 2.7; to = 3.9; break;
			case "F": from = 9.2; to = 10.8; break;
			case "G": from = 2.3; to = 3.5; break;
			case "H": from = 1.8; to = 3.4; break;
		}
	}

	//------------------------------------------------------------------------------------------------
	//! null: not one of the terrace prefabs
	protected GZ_TerracePiece Read(WorldEditorAPI api, IEntitySource src)
	{
		if (!src)
			return null;

		string name;
		BaseContainer ancestor = src.GetAncestor();
		for (int depth = 0; depth < 6 && ancestor && name.IsEmpty(); depth++)
		{
			string path = ancestor.GetResourceName();
			int at = path.IndexOf(FOLDER);
			if (at >= 0)
				name = path.Substring(at + FOLDER.Length(), path.Length() - at - FOLDER.Length());

			ancestor = ancestor.GetAncestor();
		}

		int dot = name.IndexOf(".");
		if (dot > 0)
			name = name.Substring(0, dot);

		if (name.IsEmpty())
			return null;

		IEntity entity = api.SourceToEntity(src);
		if (!entity)
			return null;

		GZ_TerracePiece piece = new GZ_TerracePiece();
		piece.m_Src = src;
		piece.m_bUpper = name.Contains("_Upper");
		piece.m_bBase = !name.Contains("_NoBase");
		int bar = name.IndexOf("_");
		if (bar > 0)
			name = name.Substring(0, bar);

		piece.m_sKind = name;
		vector mat[4];
		entity.GetWorldTransform(mat);
		piece.m_vPos = mat[3];
		vector right = mat[0];
		right[1] = 0;
		piece.m_vRight = right.Normalized();
		vector back = mat[2];
		back[1] = 0;
		piece.m_vBack = back.Normalized();
		src.Get("angleY", piece.m_fAngleY);
		return piece;
	}

	//------------------------------------------------------------------------------------------------
	protected void Snap(WorldEditorAPI api)
	{
		array<ref GZ_TerracePiece> placed = {};
		array<ref GZ_TerracePiece> movers = {};
		int count = api.GetSelectedEntitiesCount();
		for (int i = 0; i < count; i++)
		{
			GZ_TerracePiece piece = Read(api, api.GetSelectedEntity(i));
			if (!piece)
				continue;

			if (count > 1 && placed.IsEmpty() && WidthOf(piece.m_sKind) > 0)
				placed.Insert(piece);
			else
				movers.Insert(piece);
		}

		if (movers.IsEmpty())
		{
			Workbench.Dialog("Terrace Houses", "Select one terrace piece near a house that already stands, or several: the first selected house stays, the others snap to it.");
			return;
		}

		// the houses that stand there already count too: they are snapped to when only one piece is selected, and never built into
		array<ref GZ_TerracePiece> around = {};
		int total = api.GetEditorEntityCount();
		for (int e = 0; e < total; e++)
		{
			IEntitySource src = api.GetEditorEntity(e);
			if (!src || src.GetParent())
				continue;

			bool selected = false;
			foreach (GZ_TerracePiece stays : placed)
				selected = selected || stays.m_Src == src;

			foreach (GZ_TerracePiece goes : movers)
				selected = selected || goes.m_Src == src;

			if (selected)
				continue;

			GZ_TerracePiece other = Read(api, src);
			if (other && WidthOf(other.m_sKind) > 0 && vector.Distance(other.m_vPos, movers[0].m_vPos) < 80)
				around.Insert(other);
		}

		bool useAround = placed.IsEmpty();
		if (useAround && around.IsEmpty())
		{
			Workbench.Dialog("Terrace Houses", "No other terrace house stands within 80 m. Select two or more to snap them together.");
			return;
		}

		int done = 0;
		string left;
		api.BeginEntityAction("Snap terrace houses");
		while (!movers.IsEmpty())
		{
			// whichever is nearest to a free place goes first: a row grows from the house that stays
			GZ_TerraceBest best = new GZ_TerraceBest();
			best.m_fDist = m_fReach;
			foreach (int k, GZ_TerracePiece mover : movers)
			{
				TryAnchors(placed, placed, around, mover, k, best);
				if (useAround)
					TryAnchors(around, placed, around, mover, k, best);
			}

			if (best.m_iMover < 0)
			{
				foreach (GZ_TerracePiece stuck : movers)
					left = left + " " + stuck.m_sKind;

				break;
			}

			GZ_TerracePiece moved = movers[best.m_iMover];
			movers.RemoveOrdered(best.m_iMover);
			moved.m_vPos = best.m_vPos;
			moved.m_vRight = best.m_Anchor.m_vRight;
			moved.m_vBack = best.m_Anchor.m_vBack;
			moved.m_fAngleY = best.m_Anchor.m_fAngleY;
			api.SetVariableValue(moved.m_Src, null, "coords", best.m_vPos.ToString(false));
			api.SetVariableValue(moved.m_Src, null, "angleX", "0");
			api.SetVariableValue(moved.m_Src, null, "angleY", best.m_Anchor.m_fAngleY.ToString());
			api.SetVariableValue(moved.m_Src, null, "angleZ", "0");
			Print(string.Format("GZ_Terrace: %1 snapped to %2, moved %3 m", moved.m_sKind, best.m_Anchor.m_sKind, best.m_fDist.ToString(-1, 2)));
			if (WidthOf(moved.m_sKind) > 0)
				placed.Insert(moved);

			done++;
		}

		api.EndEntityAction();
		if (!left.IsEmpty())
			Print(string.Format("GZ_Terrace: no free place within %1 m for:%2 (left where they are)", m_fReach, left), LogLevel.WARNING);

		array<ref GZ_TerracePiece> houses = {};
		foreach (GZ_TerracePiece p : placed)
			houses.Insert(p);

		foreach (GZ_TerracePiece a : around)
			houses.Insert(a);

		Advise(api, houses);
		Print(string.Format("GZ_Terrace: %1 piece(s) snapped", done));
	}

	//------------------------------------------------------------------------------------------------
	//! The nearest free place for a mover against these anchors, if it beats the best so far
	protected void TryAnchors(notnull array<ref GZ_TerracePiece> anchors, notnull array<ref GZ_TerracePiece> placed, notnull array<ref GZ_TerracePiece> around, GZ_TerracePiece mover, int index, notnull GZ_TerraceBest best)
	{
		array<vector> places = {};
		foreach (GZ_TerracePiece anchor : anchors)
		{
			places.Clear();
			PlacesFor(anchor.m_sKind, mover.m_sKind, places);
			foreach (vector local : places)
			{
				vector world = anchor.ToWorld(local);
				float dist = vector.Distance(world, mover.m_vPos);
				if (dist >= best.m_fDist)
					continue;

				if (Taken(placed, anchor, local, mover.m_sKind) || Taken(around, anchor, local, mover.m_sKind))
					continue;

				best.m_fDist = dist;
				best.m_iMover = index;
				best.m_Anchor = anchor;
				best.m_vPos = world;
			}
		}
	}

	//------------------------------------------------------------------------------------------------
	//! Every place a piece can take against a house, in that house's own frame (x along the front, y up, z into the slope)
	protected static void PlacesFor(string anchor, string mover, notnull array<vector> places)
	{
		float w = WidthOf(anchor);
		float m = WidthOf(mover);
		if (m > 0)
		{
			places.Insert(Vector(w, 0, 0));
			places.Insert(Vector(-m, 0, 0));
			places.Insert(Vector(w + LANE, 0, 0));
			places.Insert(Vector(-m - LANE, 0, 0));
			for (int s = -1; s <= 1; s += 2)
			{
				// the rows above and below: flush left, flush right, middle, or just past an end
				places.Insert(Vector(0, s * ROW_UP, s * ROW_BACK));
				places.Insert(Vector(w - m, s * ROW_UP, s * ROW_BACK));
				places.Insert(Vector((w - m) * 0.5, s * ROW_UP, s * ROW_BACK));
				places.Insert(Vector(w, s * ROW_UP, s * ROW_BACK));
				places.Insert(Vector(-m, s * ROW_UP, s * ROW_BACK));
				places.Insert(Vector(LANE, s * ROW_UP, s * ROW_BACK));
				places.Insert(Vector(w - m - LANE, s * ROW_UP, s * ROW_BACK));
			}

			return;
		}

		if (mover.StartsWith("Lane"))
		{
			// between two houses, up to their roofs; or in front of the gap, up to the living floor
			places.Insert(Vector(w, ROW_UP, 0));
			places.Insert(Vector(-LANE, ROW_UP, 0));
			places.Insert(Vector(w, 0, -ROW_BACK));
			places.Insert(Vector(-LANE, 0, -ROW_BACK));
			return;
		}

		if (LandingOf(mover) > 0)
		{
			places.Insert(Vector(DoorOf(anchor) - LandingOf(mover), 0, 0));
			if (anchor == "G")		// its own stair to the roof starts at the left end of the front
				places.Insert(Vector(0.87 - LandingOf(mover), 0, 0));

			return;
		}

		if (mover == "Kerb")
		{
			// closes the side parapet of the roof behind the front part
			places.Insert(Vector(0.02, 2 * ROW_UP, 4.5));
			places.Insert(Vector(w - 0.3, 2 * ROW_UP, 4.5));
			return;
		}
	}

	//------------------------------------------------------------------------------------------------
	//! Would a house stand in another one? Loose pieces may touch
	protected bool Taken(notnull array<ref GZ_TerracePiece> houses, GZ_TerracePiece anchor, vector local, string kind)
	{
		float w = WidthOf(kind);
		if (w <= 0 && !kind.StartsWith("Lane"))
			return false;

		float up = 0;
		if (w <= 0)
		{
			w = LANE;
			if (local[2] < -1)
				return false;

			up = ROW_UP;		// a lane stair stands one floor above the foot of the houses beside it
		}

		foreach (GZ_TerracePiece house : houses)
		{
			if (vector.Dot(house.m_vRight, anchor.m_vRight) < 0.99)
				continue;		// another terrace, turned another way

			vector o = anchor.ToLocal(house.m_vPos);
			if (Math.AbsFloat(o[1] - local[1] + up) > 1.5 || Math.AbsFloat(o[2] - local[2]) > 3)
				continue;

			if (local[0] < o[0] + WidthOf(house.m_sKind) - 0.05 && o[0] < local[0] + w - 0.05)
				return true;
		}

		return false;
	}

	//------------------------------------------------------------------------------------------------
	//! What still wants a hand: the bricked-up version behind another row, and houses that hang over or sink into the ground
	protected void Advise(WorldEditorAPI api, notnull array<ref GZ_TerracePiece> houses)
	{
		foreach (GZ_TerracePiece house : houses)
		{
			float w = WidthOf(house.m_sKind);
			bool rowInFront = false;
			foreach (GZ_TerracePiece other : houses)
			{
				if (other == house || vector.Dot(other.m_vRight, house.m_vRight) < 0.99)
					continue;

				vector o = house.ToLocal(other.m_vPos);
				if (Math.AbsFloat(o[1] + ROW_UP) < 0.5 && Math.AbsFloat(o[2] + ROW_BACK) < 0.5 && o[0] < w - 0.5 && o[0] + WidthOf(other.m_sKind) > 0.5)
					rowInFront = true;
			}

			if (rowInFront && !house.m_bUpper)
				Print(string.Format("GZ_Terrace: house %1 at %2 has a row in front of its stable: use TerraceHouse_%1_Upper there, its stable openings are bricked up", house.m_sKind, house.m_vPos.ToString()), LogLevel.WARNING);

			if (!rowInFront && house.m_bUpper)
				Print(string.Format("GZ_Terrace: house %1 at %2 is the bricked-up version but has no row in front: use TerraceHouse_%1 there", house.m_sKind, house.m_vPos.ToString()), LogLevel.WARNING);

			vector front = house.ToWorld(Vector(w * 0.5, 0, -0.3));
			vector behind = house.ToWorld(Vector(w * 0.5, 0, ROW_BACK));
			float gapFront = house.m_vPos[1] - api.GetTerrainSurfaceY(front[0], front[2]);
			float cover = api.GetTerrainSurfaceY(behind[0], behind[2]) - house.m_vPos[1];
			string text = string.Format("GZ_Terrace: house %1: ground at the front %2 m below its stable floor, at the back %3 m above it", house.m_sKind, gapFront.ToString(-1, 1), cover.ToString(-1, 1));
			float down = 0.9;
			if (house.m_bBase)
				down = 7.2;

			if (!rowInFront && gapFront > down)
				Print(text + string.Format(": it hangs over, the walls only go %1 m down. Raise the ground or lower the terrace", down), LogLevel.WARNING);
			else if (cover < 2)
				Print(text + ": the back of the stable stands free. It looks finished from there too, except with a tunnel: then raise the ground to 3.4 m");
			else
				Print(text);
		}
	}

	//------------------------------------------------------------------------------------------------
	protected string RandomRows()
	{
		RandomGenerator random = new RandomGenerator();
		random.SetSeed(System.GetTickCount());
		array<string> kinds = {"A", "B", "C", "D", "E", "F", "G", "H"};
		string rows;
		string last;
		for (int r = 0; r < Math.ClampInt(m_iRandomRows, 1, 8); r++)
		{
			if (r > 0)
			{
				rows = rows + " / ";
				if (random.RandInt(0, 2) == 0)
					rows = rows + "2 ";
			}

			int count = Math.ClampInt(m_iRandomHouses, 1, 12);
			int lane = random.RandInt(1, Math.Max(count, 2));
			for (int h = 0; h < count; h++)
			{
				if (h == lane)
					rows = rows + "L ";

				string kind = kinds[random.RandInt(0, 8)];
				while (kind == last)		// never the same house twice side by side
					kind = kinds[random.RandInt(0, 8)];

				last = kind;
				rows = rows + kind + " ";
			}
		}

		return rows;
	}

	//------------------------------------------------------------------------------------------------
	protected void Build(WorldEditorAPI api, string rows)
	{
		GZ_TerracePiece first;
		if (api.GetSelectedEntitiesCount() == 1)
			first = Read(api, api.GetSelectedEntity(0));

		if (!first || WidthOf(first.m_sKind) <= 0)
		{
			Workbench.Dialog("Terrace Houses", "Select exactly one terrace house (A to H). It becomes the first house of the front row; the others are built from it, to its right and up the slope behind it.");
			return;
		}

		rows.ToUpper();
		array<string> lines = {};
		rows.Split("/", lines, false);
		array<ref GZ_TerracePiece> houses = {};
		houses.Insert(first);
		array<string> frontKinds = {};
		array<float> frontX = {};
		int made = 0;
		bool usedFirst = false;
		RandomGenerator random = new RandomGenerator();
		random.SetSeed(System.GetTickCount());
		Print("GZ_Terrace: building: " + rows);
		api.BeginEntityAction("Build terrace");
		foreach (int r, string line : lines)
		{
			array<string> tokens = {};
			line.Split(" ", tokens, true);
			float x = 0;
			vector row = Vector(0, r * ROW_UP, r * ROW_BACK);
			foreach (string token : tokens)
			{
				if (token.IsEmpty())
					continue;

				if (token == "L")
				{
					if (Create(api, first, RandomLane(random), Vector(x, row[1] + ROW_UP, row[2])))
						made++;

					if (r == 0 && Create(api, first, RandomLane(random), Vector(x, 0, -ROW_BACK)))
						made++;

					x += LANE;
					continue;
				}

				float width = WidthOf(token);
				if (width <= 0)
				{
					float gap = token.ToFloat();
					if (gap <= 0)
						Print("GZ_Terrace: '" + token + "' is not A to H, L or a number: left out", LogLevel.WARNING);

					x += gap;
					continue;
				}

				if (r == 0 && !usedFirst)
				{
					// the selected house stands here already, whatever letter was written
					usedFirst = true;
					frontKinds.Insert(first.m_sKind);
					frontX.Insert(0);
					x = WidthOf(first.m_sKind);
					if (token != first.m_sKind)
						Print(string.Format("GZ_Terrace: the first house is the selected one, %1, not %2", first.m_sKind, token));

					continue;
				}

				string kind = token;
				if (r > 0)
					kind = token + "_Upper";

				IEntitySource src = Create(api, first, kind, Vector(x, row[1], row[2]));
				if (src)
				{
					made++;
					GZ_TerracePiece piece = Read(api, src);
					if (piece)
						houses.Insert(piece);
				}

				if (r == 0)
				{
					frontKinds.Insert(token);
					frontX.Insert(x);
				}

				x += width;
			}
		}

		if (m_bFrontStairs)
			made += FrontStairs(api, first, frontKinds, frontX, random);

		api.EndEntityAction();
		Advise(api, houses);
		Print(string.Format("GZ_Terrace: %1 piece(s) built. Ctrl+Z takes the terrace away again", made));
	}

	//------------------------------------------------------------------------------------------------
	protected int FrontStairs(WorldEditorAPI api, GZ_TerracePiece first, notnull array<string> kinds, notnull array<float> xs, notnull RandomGenerator random)
	{
		int made = 0;
		float lastEnd = -100;
		string lastStair;
		array<string> all = {"Front", "FrontR", "FrontCorner", "FrontWide"};
		foreach (int i, string kind : kinds)
		{
			// every stair that fits, but not the one the house before has, if there is a choice
			array<string> fits = {};
			foreach (string stair : all)
			{
				float from = xs[i] + DoorOf(kind) - LandingOf(stair);
				float to = from + LengthOf(stair);
				bool blocked = from < lastEnd;
				foreach (int j, string other : kinds)
				{
					float a, b;
					StableDoorOf(other, a, b);
					if (from < xs[j] + b - 0.25 && to > xs[j] + a + 0.25)
						blocked = true;
				}

				if (!blocked)
					fits.Insert(stair);
			}

			if (fits.Count() > 1)
				fits.RemoveItem(lastStair);

			if (fits.IsEmpty())
			{
				Print(string.Format("GZ_Terrace: no front stair for house %1 (number %2 of the front row): it would block a stable door or another stair", kind, i + 1));
				continue;
			}

			string pick = fits[random.RandInt(0, fits.Count())];
			float at = xs[i] + DoorOf(kind) - LandingOf(pick);
			if (!Create(api, first, pick, Vector(at, 0, 0)))
				continue;

			lastEnd = at + LengthOf(pick);
			lastStair = pick;
			made++;
		}

		return made;
	}

	//------------------------------------------------------------------------------------------------
	protected IEntitySource Create(WorldEditorAPI api, GZ_TerracePiece first, string kind, vector local)
	{
		vector pos = first.ToWorld(local);
		IEntitySource src = api.CreateEntity(PrefabOf(kind), "", api.GetCurrentEntityLayerId(), null, pos, vector.Zero);
		if (!src)
		{
			Print("GZ_Terrace: could not create TerraceHouse_" + kind, LogLevel.WARNING);
			return null;
		}

		// position and turn written as the editor writes them, so that the new house is turned exactly as the first one
		api.SetVariableValue(src, null, "coords", pos.ToString(false));
		api.SetVariableValue(src, null, "angleY", first.m_fAngleY.ToString());
		return src;
	}
}

//! The quick way: snaps the selection at once, without the window
[WorkbenchPluginAttribute(name: "Terrace Houses: snap selected", description: "Snaps the selected terrace houses together on their grid at once. The first selected stays.", shortcut: "Ctrl+Shift+H", wbModules: {"WorldEditor"}, awesomeFontCode: 0xF0C1)]
class GZ_TerraceSnapPlugin : GZ_TerracePlugin
{
	//------------------------------------------------------------------------------------------------
	override void Run()
	{
		WorldEditorAPI api = GetApi();
		if (api)
			Snap(api);
	}
}
#endif
