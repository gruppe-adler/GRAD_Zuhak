#ifdef WORKBENCH
//! The canal as it stands in the editor's world: what the pieces are, where their ends are, and putting them back on the
//! ground. Shared by the canal tool (WorkbenchGame) and the pieces' own component, which is why it lives here

//! What the kit's pieces are made of
class GZ_CanalKit
{
	static const int STRAIGHT = 0;
	static const int CURVE_FIRST = 1;	// 5L, 5R, 10L, 10R, 15L, 15R
	static const int CURVE_LAST = 6;
	static const int OUTLET_L = 7;
	static const int OUTLET_R = 8;
	static const int TEE = 9;
	static const int START = 10;
	static const int END = 11;
	static const int BRIDGE = 12;
	static const int WIDEN = 13;		// 1 m to the next width up (there is none for the widest)
	static const int NARROW = 14;		// 1 m to the next width down (none for the narrowest)
	static const int CAR_BRIDGE = 15;
	static const int CURVE_30_L = 16;
	static const int CURVE_30_R = 17;
	static const int COUNT = 18;
	static const int WIDTHS = 3;
	static const string FOLDER = "Structures/Irrigation/Canal/GZ_Canal_";

	//------------------------------------------------------------------------------------------------
	static string NameOf(int kind)
	{
		array<string> names = {"Straight_1", "Curve_5_L", "Curve_5_R", "Curve_10_L", "Curve_10_R", "Curve_15_L", "Curve_15_R", "Outlet_L", "Outlet_R", "T", "Start", "End", "Bridge_1", "Widen", "Narrow", "CarBridge", "Curve_30_L", "Curve_30_R"};
		return names[kind];
	}

	//------------------------------------------------------------------------------------------------
	static string WidthName(int width)
	{
		array<string> names = {"0.15 m", "0.25 m", "0.35 m"};
		return names[width];
	}

	//------------------------------------------------------------------------------------------------
	//! width * COUNT + kind of a prefab of the kit, -1 for anything else
	static int CodeOf(string path)
	{
		string folder = FOLDER;
		string widths = "SML";
		int at = path.IndexOf(folder);
		if (at < 0 || !path.EndsWith(".et"))
			return -1;

		int from = at + folder.Length();
		int width = widths.IndexOf(path.Substring(from, 1));
		if (width < 0)
			return -1;

		string name = path.Substring(from + 2, path.Length() - from - 5);
		for (int kind = 0; kind < COUNT; kind++)
		{
			if (NameOf(kind) == name)
				return width * COUNT + kind;
		}

		return -1;
	}

	//------------------------------------------------------------------------------------------------
	//! Where a channel piece of that turn ends, from its entry, heading +Z
	static vector Chord(float turn)
	{
		if (Math.AbsFloat(turn) < 0.1)
			return "0 0 1";

		float r = turn * Math.DEG2RAD;
		return Vector((1 - Math.Cos(r)) / r, 0, Math.Sin(r) / r);
	}

	//------------------------------------------------------------------------------------------------
	//! Degrees a curve turns the way the water runs, right positive
	static float TurnOf(int kind)
	{
		if (kind == CURVE_30_L)
			return -30;

		if (kind == CURVE_30_R)
			return 30;

		if (kind < CURVE_FIRST || kind > CURVE_LAST)
			return 0;

		int step = (kind - CURVE_FIRST) / 2 + 1;
		float degrees = step * 5;
		if ((kind - CURVE_FIRST) % 2 == 0)
			return -degrees;

		return degrees;
	}

	//------------------------------------------------------------------------------------------------
	//! Widths up (or down) from the piece's own at that end
	static int WidthStep(int kind, int port)
	{
		if (port != 1)
			return 0;

		if (kind == WIDEN)
			return 1;

		if (kind == NARROW)
			return -1;

		return 0;
	}

	//------------------------------------------------------------------------------------------------
	static int PortCount(int kind)
	{
		if (kind == TEE)
			return 3;

		if (kind == START || kind == END)
			return 1;

		return 2;
	}

	//------------------------------------------------------------------------------------------------
	//! Where an end of the piece is, from its pivot
	static vector PortPos(int kind, int width, int port)
	{
		if (kind == TEE)
		{
			if (port == 1)
				return "0 0 2";

			if (port == 2)
				return Vector(0.95 + 0.05 * width, 0, 1);

			return vector.Zero;
		}

		if (kind == START)
			return "0 0 1.2";

		if (port == 0)
			return vector.Zero;

		if (kind == CAR_BRIDGE)
			return "0 0 3";

		return Chord(TurnOf(kind));
	}

	//------------------------------------------------------------------------------------------------
	//! Heading out of the piece at that end, degrees
	static float PortYaw(int kind, int port)
	{
		if (kind == START)
			return 0;

		if (port == 0)
			return 180;

		if (kind == TEE)
		{
			if (port == 2)
				return 90;

			return 0;
		}

		return TurnOf(kind);
	}

	//------------------------------------------------------------------------------------------------
	//! Does the water leave the piece there?
	static bool IsExit(int kind, int port)
	{
		return kind == START || port > 0;
	}

	//------------------------------------------------------------------------------------------------
	//! The point the slope is measured to when joined by this end: the far end (a start or an end: its closed head)
	static vector FarPoint(int kind, int width, int port)
	{
		if (kind == START)
			return vector.Zero;

		if (kind == END)
			return "0 0 1.2";

		vector from = PortPos(kind, width, port);
		vector best = from;
		for (int p = 0; p < PortCount(kind); p++)
		{
			vector at = PortPos(kind, width, p);
			if (Math.AbsFloat(at[2] - from[2]) > Math.AbsFloat(best[2] - from[2]))
				best = at;
		}

		return best;
	}
}

//! A canal piece that stands in the world
class GZ_CanalPiece
{
	IEntitySource m_Src;
	int m_iKind;
	int m_iWidth;
}

//! One end of a piece in the world, with where it is right now
class GZ_CanalPort
{
	int m_iWorld;		// index in the tool's piece list
	int m_iPort;
	int m_iWidth;
	bool m_bExit;
	vector m_vPos;
	vector m_vDir;		// out of the piece, flat
}

class GZ_CanalNet
{
	static const float OCCUPIED_WITHIN = 0.25;		// ends this close are one joint
	static float s_fMaxSlope = 8;					// the canal tool's settings, once it has been used
	static bool s_bWater = true;
	protected static float s_fPitchSign = 1;		// which way the editor tips an entity; read back after moving one
	protected static IEntitySource s_Asked;			// a re-seat box was clicked on this piece and nothing has run yet
	protected static bool s_bAskedAll;

	//------------------------------------------------------------------------------------------------
	//! For the pieces' component, which must not re-seat itself: moving a piece re-creates its components, and one that
	//! is deleted while its own code runs crashes Workbench
	static void Ask(IEntitySource picked, bool everything)
	{
		s_bAskedAll = everything || (s_Asked && s_bAskedAll);
		s_Asked = picked;
	}

	//------------------------------------------------------------------------------------------------
	//! Runs a re-seat that was asked for, as an editor action of its own. For a tool to call
	static void RunAsked(WorldEditorAPI api)
	{
		if (!s_Asked)
			return;

		IEntitySource picked = s_Asked;
		bool everything = s_bAskedAll;
		s_Asked = null;
		s_bAskedAll = false;
		api.BeginEntityAction("Canal: back on the ground");
		Reseat(api, picked, everything);
		api.EndEntityAction();
	}

	//------------------------------------------------------------------------------------------------
	//! width * COUNT + kind of what an entity was made from (also a child prefab of a kit prefab), -1 for anything else
	static int CodeOfSource(IEntitySource src)
	{
		BaseContainer ancestor = src.GetAncestor();
		for (int depth = 0; depth < 6 && ancestor; depth++)
		{
			string path = ancestor.GetResourceName();
			int code = GZ_CanalKit.CodeOf(path);
			if (code >= 0)
				return code;

			ancestor = ancestor.GetAncestor();
		}

		return -1;
	}

	//------------------------------------------------------------------------------------------------
	//! Every canal piece in the world, and the polylines of the canal's water
	static void Pieces(WorldEditorAPI api, notnull array<ref GZ_CanalPiece> pieces, notnull array<IEntitySource> water)
	{
		pieces.Clear();
		water.Clear();
		int count = api.GetEditorEntityCount();
		for (int i = 0; i < count; i++)
		{
			IEntitySource src = api.GetEditorEntity(i);
			if (!src || src.GetParent())
				continue;

			int code = CodeOfSource(src);
			if (code < 0)
			{
				if (src.GetName().StartsWith(GZ_CanalRiver.NAME))
					water.Insert(src);

				continue;
			}

			GZ_CanalPiece piece = new GZ_CanalPiece();
			piece.m_Src = src;
			piece.m_iKind = code % GZ_CanalKit.COUNT;
			piece.m_iWidth = code / GZ_CanalKit.COUNT;
			pieces.Insert(piece);
		}
	}

	//------------------------------------------------------------------------------------------------
	protected static int CellKey(int x, int z)
	{
		return (x * 73856093) ^ (z * 19349663);
	}

	//------------------------------------------------------------------------------------------------
	//! Every end of every piece as the pieces stand now, and which of them are open
	static void Ports(WorldEditorAPI api, notnull array<ref GZ_CanalPiece> pieces, notnull array<ref GZ_CanalPort> all, notnull array<ref GZ_CanalPort> open)
	{
		all.Clear();
		open.Clear();
		map<int, ref array<int>> cells = new map<int, ref array<int>>();
		foreach (int w, GZ_CanalPiece piece : pieces)
		{
			IEntity entity = api.SourceToEntity(piece.m_Src);
			if (!entity)
				continue;

			vector mat[4];
			entity.GetWorldTransform(mat);
			int turned = GZ_CanalWater.TurnedArms(piece.m_Src);
			for (int p = 0; p < GZ_CanalKit.PortCount(piece.m_iKind); p++)
			{
				vector local = GZ_CanalKit.PortPos(piece.m_iKind, piece.m_iWidth, p);
				float heading = GZ_CanalKit.PortYaw(piece.m_iKind, p) * Math.DEG2RAD;
				vector dir = mat[0] * Math.Sin(heading) + mat[2] * Math.Cos(heading);
				dir[1] = 0;
				GZ_CanalPort port = new GZ_CanalPort();
				port.m_iWorld = w;
				port.m_iPort = p;
				port.m_iWidth = piece.m_iWidth + GZ_CanalKit.WidthStep(piece.m_iKind, p);
				// where the water leaves now: a turned arm has it the other way round
				int arm = 0;
				if (piece.m_iKind == GZ_CanalKit.TEE)
					arm = p;

				port.m_bExit = GZ_CanalKit.IsExit(piece.m_iKind, p);
				if (turned & (1 << arm))
					port.m_bExit = !port.m_bExit;

				port.m_vPos = mat[3] + mat[0] * local[0] + mat[1] * local[1] + mat[2] * local[2];
				port.m_vDir = dir.Normalized();

				int cellX = Math.Floor(port.m_vPos[0]);
				int cellZ = Math.Floor(port.m_vPos[2]);
				int key = CellKey(cellX, cellZ);
				array<int> cell;
				if (!cells.Find(key, cell))
				{
					cell = new array<int>();
					cells.Insert(key, cell);
				}

				cell.Insert(all.Count());
				all.Insert(port);
			}
		}

		foreach (GZ_CanalPort some : all)
		{
			if (IsFree(some, all, cells))
				open.Insert(some);
		}
	}

	//------------------------------------------------------------------------------------------------
	//! No end of another piece sits here
	protected static bool IsFree(GZ_CanalPort port, notnull array<ref GZ_CanalPort> all, map<int, ref array<int>> cells)
	{
		int x = Math.Floor(port.m_vPos[0]);
		int z = Math.Floor(port.m_vPos[2]);
		for (int dx = -1; dx <= 1; dx++)
		{
			for (int dz = -1; dz <= 1; dz++)
			{
				array<int> cell;
				if (!cells.Find(CellKey(x + dx, z + dz), cell))
					continue;

				foreach (int i : cell)
				{
					GZ_CanalPort other = all[i];
					if (other.m_iWorld != port.m_iWorld && vector.Distance(other.m_vPos, port.m_vPos) < OCCUPIED_WITHIN)
						return false;
				}
			}
		}

		return true;
	}

	//------------------------------------------------------------------------------------------------
	//! The joint at a place (flat), made if there is none
	protected static int JointAt(vector pos, notnull array<vector> joints, notnull map<int, ref array<int>> cells)
	{
		int x = Math.Floor(pos[0]);
		int z = Math.Floor(pos[2]);
		array<int> cell;
		for (int dx = -1; dx <= 1; dx++)
		{
			for (int dz = -1; dz <= 1; dz++)
			{
				if (!cells.Find(CellKey(x + dx, z + dz), cell))
					continue;

				foreach (int j : cell)
				{
					if (vector.Distance(joints[j], pos) < OCCUPIED_WITHIN)
						return j;
				}
			}
		}

		int made = joints.Insert(pos);
		if (!cells.Find(CellKey(x, z), cell))
		{
			cell = new array<int>();
			cells.Insert(CellKey(x, z), cell);
		}

		cell.Insert(made);
		return made;
	}

	//------------------------------------------------------------------------------------------------
	protected static void Link(notnull map<int, ref array<int>> links, int from, int to)
	{
		array<int> list;
		if (!links.Find(from, list))
		{
			list = new array<int>();
			links.Insert(from, list);
		}

		list.Insert(to);
		if (!links.Find(to, list))
		{
			list = new array<int>();
			links.Insert(to, list);
		}

		list.Insert(from);
	}

	//------------------------------------------------------------------------------------------------
	//! Puts the pieces joined to `picked` (or every canal) back on the ground: place and heading stay, height and tilt
	//! follow the terrain at the joints, evened out along a run. Lays their water again. Call inside an editor action.
	//! `planned`: places whose ground is about to be somewhere else (x, the height it will have, z)
	static void Reseat(WorldEditorAPI api, IEntitySource picked, bool everything, array<vector> planned = null)
	{
		array<ref GZ_CanalPiece> pieces = {};
		array<IEntitySource> water = {};
		Pieces(api, pieces, water);
		array<ref GZ_CanalPort> all = {};
		array<ref GZ_CanalPort> open = {};
		Ports(api, pieces, all, open);

		// the joints of each piece. A closed head counts as one too: its height sets the end piece's tilt
		array<vector> joints = {};
		map<int, ref array<int>> cells = new map<int, ref array<int>>();
		array<ref array<int>> ofPiece = {};
		array<ref array<vector>> portPos = {};
		foreach (GZ_CanalPiece some : pieces)
		{
			ofPiece.Insert(new array<int>());
			portPos.Insert(new array<vector>());
		}

		foreach (GZ_CanalPort port : all)
		{
			vector flat = port.m_vPos;
			flat[1] = 0;
			ofPiece[port.m_iWorld].Insert(JointAt(flat, joints, cells));
			portPos[port.m_iWorld].Insert(port.m_vPos);
		}

		foreach (int h, GZ_CanalPiece head : pieces)
		{
			if (GZ_CanalKit.PortCount(head.m_iKind) != 1 || ofPiece[h].IsEmpty())
				continue;

			IEntity standing = api.SourceToEntity(head.m_Src);
			vector mat[4];
			standing.GetWorldTransform(mat);
			vector local = GZ_CanalKit.FarPoint(head.m_iKind, head.m_iWidth, 0);
			vector far = mat[3] + mat[0] * local[0] + mat[1] * local[1] + mat[2] * local[2];
			far[1] = 0;
			ofPiece[h].Insert(JointAt(far, joints, cells));
		}

		// which pieces: all joined to the picked one, branches included
		array<bool> chosen = {};
		array<bool> reached = {};
		reached.Resize(joints.Count());
		for (int r = 0; r < joints.Count(); r++)
		{
			reached[r] = false;
		}

		foreach (int c, GZ_CanalPiece one : pieces)
		{
			chosen.Insert(everything || one.m_Src == picked);
			if (!chosen[c])
				continue;

			foreach (int first : ofPiece[c])
			{
				reached[first] = true;
			}
		}

		bool grew = true;
		while (grew)
		{
			grew = false;
			foreach (int g, array<int> ends : ofPiece)
			{
				if (chosen[g])
					continue;

				bool touches = false;
				foreach (int end : ends)
				{
					touches = touches || reached[end];
				}

				if (!touches)
					continue;

				chosen[g] = true;
				grew = true;
				foreach (int more : ends)
				{
					reached[more] = true;
				}
			}
		}

		// the ground at the joints, small bumps rounded off where a run just passes through
		array<float> heights = {};
		foreach (vector joint : joints)
		{
			float ground = 0;
			api.TryGetTerrainSurfaceY(joint[0], joint[2], ground);
			if (planned)
			{
				float closest = 0.75 * 0.75;		// a closed head's far end is this far from its last place
				foreach (vector place : planned)
				{
					float apart = vector.DistanceSqXZ(joint, place);
					if (apart < closest)
					{
						closest = apart;
						ground = place[1];
					}
				}
			}

			heights.Insert(ground);
		}

		map<int, ref array<int>> links = new map<int, ref array<int>>();
		foreach (int l, array<int> of : ofPiece)
		{
			if (!chosen[l] || of.Count() < 2)
				continue;

			Link(links, of[0], of[1]);
			if (of.Count() > 2)
			{
				Link(links, of[0], of[2]);
				Link(links, of[1], of[2]);
			}
		}

		for (int pass = 0; pass < 2; pass++)
		{
			array<float> before = {};
			before.Copy(heights);
			foreach (int at, array<int> next : links)
			{
				if (next.Count() == 2)
					heights[at] = 0.25 * before[next[0]] + 0.5 * before[at] + 0.25 * before[next[1]];
			}
		}

		// a T junction is one rigid piece: its branch leaves at the height of its middle
		foreach (int t, GZ_CanalPiece tee : pieces)
		{
			if (chosen[t] && tee.m_iKind == GZ_CanalKit.TEE && ofPiece[t].Count() == 3)
				heights[ofPiece[t][2]] = (heights[ofPiece[t][0]] + heights[ofPiece[t][1]]) * 0.5;
		}

		int moved = 0;
		int steep = 0;
		float steepest = Math.Sin(s_fMaxSlope * Math.DEG2RAD);
		foreach (int i, GZ_CanalPiece piece : pieces)
		{
			if (!chosen[i] || ofPiece[i].Count() < 2)
				continue;

			vector near = GZ_CanalKit.PortPos(piece.m_iKind, piece.m_iWidth, 0);
			vector farLocal;
			if (GZ_CanalKit.PortCount(piece.m_iKind) == 1)
				farLocal = GZ_CanalKit.FarPoint(piece.m_iKind, piece.m_iWidth, 0);
			else
				farLocal = GZ_CanalKit.PortPos(piece.m_iKind, piece.m_iWidth, 1);

			float run = farLocal[2] - near[2];
			float rise = heights[ofPiece[i][1]] - heights[ofPiece[i][0]];
			float ratio = rise / run;
			if (Math.AbsFloat(ratio) > steepest)
			{
				ratio = Math.Clamp(ratio, -steepest, steepest);
				steep++;
			}

			vector entry = portPos[i][0];
			entry[1] = heights[ofPiece[i][0]] + (rise - ratio * run) * 0.5;
			Move(api, piece.m_Src, near, entry, Math.Asin(ratio) * Math.RAD2DEG);
			moved++;
		}

		if (s_bWater)
		{
			Ports(api, pieces, all, open);
			array<vector> where = {};
			foreach (GZ_CanalPort seated : all)
			{
				if (chosen[seated.m_iWorld])
					where.Insert(seated.m_vPos);
			}

			GZ_CanalWater.Sync(api, pieces, all, water, where, everything);
		}

		Print(string.Format("GZ canal: %1 piece(s) put on the ground, %2 steeper than the %3 degree limit (they leave a step)", moved, steep, s_fMaxSlope));
	}

	//------------------------------------------------------------------------------------------------
	//! The entity's tilt, heading and roll kept
	protected static void SetPitch(WorldEditorAPI api, IEntitySource src, float pitch)
	{
		vector angles;
		src.Get("angles", angles);
		angles[0] = pitch;
		api.SetVariableValue(src, null, "angles", angles.ToString(false));
	}

	//------------------------------------------------------------------------------------------------
	//! Tips a piece to `pitch` (positive: nose up) with its heading kept, so that its point `local` lands on `at`
	protected static void Move(WorldEditorAPI api, IEntitySource src, vector local, vector at, float pitch)
	{
		IEntity entity = api.SourceToEntity(src);
		if (!entity)
			return;

		vector mat[4];
		entity.GetWorldTransform(mat);
		float y = Math.Atan2(mat[2][0], mat[2][2]);
		float p = pitch * Math.DEG2RAD;
		vector right = Vector(Math.Cos(y), 0, -Math.Sin(y));
		vector up = Vector(-Math.Sin(y) * Math.Sin(p), Math.Cos(p), -Math.Cos(y) * Math.Sin(p));
		vector forward = Vector(Math.Sin(y) * Math.Cos(p), Math.Sin(p), Math.Cos(y) * Math.Cos(p));
		vector origin = at - (right * local[0] + up * local[1] + forward * local[2]);

		SetPitch(api, src, pitch * s_fPitchSign);
		api.SetVariableValue(src, null, "coords", origin.ToString(false));
		entity = api.SourceToEntity(src);
		if (!entity)
			return;

		entity.GetWorldTransform(mat);
		if (Math.AbsFloat(pitch) > 0.3 && mat[2][1] * pitch < 0)
		{
			s_fPitchSign = -s_fPitchSign;
			SetPitch(api, src, pitch * s_fPitchSign);
		}

		// a piece whose height is stored from the ground up: allow for the difference
		float off = entity.GetOrigin()[1] - origin[1];
		if (Math.AbsFloat(off) > 0.005)
		{
			origin[1] = origin[1] - off;
			api.SetVariableValue(src, null, "coords", origin.ToString(false));
		}
	}
}
#endif
