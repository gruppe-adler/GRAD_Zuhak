#ifdef WORKBENCH
//! Plans one tunnel network as data: which piece goes where, at what turn. Nothing is placed in the world here, so many
//! layouts can be tried and only the best one built. Every random choice comes from one RandomGenerator seeded with
//! the layout seed, and pieces are always considered in catalog order, so the same seed, settings, catalog and ground
//! give the same network.

class GZ_TunnelGenSettings
{
	int m_iSeed = 0;
	int m_iCandidates = 8;

	float m_fTargetLength = 300;
	float m_fMaxReach = 150;
	int m_iMaxRooms = 6;
	float m_fRoomSpacing = 40;
	bool m_bLargeRooms = true;
	bool m_bRoomsOnce = true;		// each room at most once per network (junctions may repeat)
	bool m_bRoomAtDeadEnds = true;	// a corridor that ends gets a room there if one fits, before a plain dead end
	bool m_bVariedEnds = true;		// a plain dead end shows why the digging stopped (Plug_HardRock, _Collapse, _DigFace) where one fits
	float m_fThemeSwitch = 0.15;	// weight of a piece of the other theme (dug <-> cave); Brk_ pieces bridge both

	float m_fBranchChance = 0.5;
	float m_fSideBranchMin = 15;
	float m_fSideBranchMax = 60;
	float m_fStraightWeight = 3;
	float m_fLongStraightShare = 0.5;
	float m_fTurnWeight = 1.5;
	float m_fUTurnWeight = 0.2;
	float m_fWiggleWeight = 1;
	float m_fHumpWeight = 0.4;
	float m_fWaterTrapWeight = 0.2;
	float m_fHoldBearing = 0.6;

	float m_fStandingWeight = 1;
	float m_fCrouchWeight = 0.6;
	float m_fProneWeight = 0.2;

	float m_fMinCover = 1;
	bool m_bCheckCover = true;
	float m_fEntranceExposure = 2;
	float m_fTargetCover = 3.5;
	float m_fSlopeWeight = 1;
	float m_fUpTurnWeight = 0.4;
	float m_fLadderWeight = 0.15;
	int m_iMaxLevelChanges = 8;

	int m_iExtraEntrances = 1;
	float m_fEntranceSpacing = 70;
	float m_fEntranceTolerance = 1.0;
	bool m_bEntranceStaircase = true;
	bool m_bEntranceHole = true;
	bool m_bEntranceRocky = true;
	bool m_bEntranceHillCrawl = true;

	bool m_bMasksAtDoorways = true;
	bool m_bMasksAtAllJoints = true;
	bool m_bAvoidExisting = true;
	bool m_bAvoidWorld = true;
	bool m_bIgnorePlants = true;
	bool m_bLightBlockers = false;
	float m_fMaxStraightRun = 6;
	int m_iKit = GZ_TunnelCatalog.KIT_TT;
	float m_fSplineTolerance = 3;

	// Connect mode (2 or more entrances selected): how far each entrance but the first may be moved to meet the tunnel
	float m_fDockMove = 2;		// horizontally, metres
	float m_fDockTurn = 20;		// turn, degrees
	float m_fDockRise = 0.6;	// height, metres (the slope piece rises 1.2: half of that makes every height reachable)

	// Timbering (chosen when placing, so it doesn't change the layout): see GZ_TunnelTimber
	bool m_bTimber = false;
	int m_iLampEvery = 3;

	//------------------------------------------------------------------------------------------------
	//! Everything that shapes a layout, as key=value; (the seed is kept separately)
	string Write()
	{
		string s = "";
		s += "candidates=" + m_iCandidates + ";length=" + m_fTargetLength + ";reach=" + m_fMaxReach + ";";
		s += "rooms=" + m_iMaxRooms + ";roomSpacing=" + m_fRoomSpacing + ";largeRooms=" + Bs(m_bLargeRooms) + ";";
		s += "roomsOnce=" + Bs(m_bRoomsOnce) + ";roomEnds=" + Bs(m_bRoomAtDeadEnds) + ";variedEnds=" + Bs(m_bVariedEnds) + ";theme=" + m_fThemeSwitch + ";";
		s += "branch=" + m_fBranchChance + ";sideMin=" + m_fSideBranchMin + ";sideMax=" + m_fSideBranchMax + ";";
		s += "straight=" + m_fStraightWeight + ";longShare=" + m_fLongStraightShare + ";turn=" + m_fTurnWeight + ";uturn=" + m_fUTurnWeight + ";";
		s += "wiggle=" + m_fWiggleWeight + ";hump=" + m_fHumpWeight + ";water=" + m_fWaterTrapWeight + ";hold=" + m_fHoldBearing + ";";
		s += "standing=" + m_fStandingWeight + ";crouch=" + m_fCrouchWeight + ";prone=" + m_fProneWeight + ";";
		s += "minCover=" + m_fMinCover + ";checkCover=" + Bs(m_bCheckCover) + ";exposure=" + m_fEntranceExposure + ";";
		s += "targetCover=" + m_fTargetCover + ";slope=" + m_fSlopeWeight + ";";
		s += "upturn=" + m_fUpTurnWeight + ";ladder=" + m_fLadderWeight + ";maxLevels=" + m_iMaxLevelChanges + ";";
		s += "entrances=" + m_iExtraEntrances + ";entranceSpacing=" + m_fEntranceSpacing + ";entranceTol=" + m_fEntranceTolerance + ";";
		s += "eStair=" + Bs(m_bEntranceStaircase) + ";eHole=" + Bs(m_bEntranceHole) + ";";
		s += "eRocky=" + Bs(m_bEntranceRocky) + ";eHill=" + Bs(m_bEntranceHillCrawl) + ";";
		// (a long chain of + is "too complex" for the compiler: a few short ones)
		s += "masksDoor=" + Bs(m_bMasksAtDoorways) + ";masksAll=" + Bs(m_bMasksAtAllJoints) + ";";
		s += "avoid=" + Bs(m_bAvoidExisting) + ";avoidWorld=" + Bs(m_bAvoidWorld) + ";ignorePlants=" + Bs(m_bIgnorePlants) + ";";
		s += "blockers=" + Bs(m_bLightBlockers) + ";maxRun=" + m_fMaxStraightRun + ";kit=" + m_iKit + ";";
		s += "splineTol=" + m_fSplineTolerance + ";";
		s += "dockMove=" + m_fDockMove + ";dockTurn=" + m_fDockTurn + ";dockRise=" + m_fDockRise + ";";
		s += "timber=" + Bs(m_bTimber) + ";lampEvery=" + m_iLampEvery + ";";
		return s;
	}

	//------------------------------------------------------------------------------------------------
	protected string Bs(bool value)
	{
		if (value)
			return "1";

		return "0";
	}

	//------------------------------------------------------------------------------------------------
	protected bool B(string value)
	{
		value.ToLower();
		return value == "1" || value == "true";
	}

	//------------------------------------------------------------------------------------------------
	void Read(string text)
	{
		array<string> pairs = {};
		text.Split(";", pairs, true);
		foreach (string pair : pairs)
		{
			int eq = pair.IndexOf("=");
			if (eq <= 0)
				continue;

			string key = pair.Substring(0, eq);
			string v = pair.Substring(eq + 1, pair.Length() - eq - 1);
			float f = v.ToFloat();
			int i = v.ToInt();
			switch (key)
			{
				case "candidates": m_iCandidates = i; break;
				case "length": m_fTargetLength = f; break;
				case "reach": m_fMaxReach = f; break;
				case "rooms": m_iMaxRooms = i; break;
				case "roomSpacing": m_fRoomSpacing = f; break;
				case "largeRooms": m_bLargeRooms = B(v); break;
				case "roomsOnce": m_bRoomsOnce = B(v); break;
				case "roomEnds": m_bRoomAtDeadEnds = B(v); break;
				case "variedEnds": m_bVariedEnds = B(v); break;
				case "theme": m_fThemeSwitch = f; break;
				case "branch": m_fBranchChance = f; break;
				case "sideMin": m_fSideBranchMin = f; break;
				case "sideMax": m_fSideBranchMax = f; break;
				case "straight": m_fStraightWeight = f; break;
				case "longShare": m_fLongStraightShare = f; break;
				case "turn": m_fTurnWeight = f; break;
				case "uturn": m_fUTurnWeight = f; break;
				case "wiggle": m_fWiggleWeight = f; break;
				case "hump": m_fHumpWeight = f; break;
				case "water": m_fWaterTrapWeight = f; break;
				case "hold": m_fHoldBearing = f; break;
				case "standing": m_fStandingWeight = f; break;
				case "crouch": m_fCrouchWeight = f; break;
				case "prone": m_fProneWeight = f; break;
				case "minCover": m_fMinCover = f; break;
				case "checkCover": m_bCheckCover = B(v); break;
				case "exposure": m_fEntranceExposure = f; break;
				case "targetCover": m_fTargetCover = f; break;
				case "slope": m_fSlopeWeight = f; break;
				case "upturn": m_fUpTurnWeight = f; break;
				case "ladder": m_fLadderWeight = f; break;
				case "maxLevels": m_iMaxLevelChanges = i; break;
				case "entrances": m_iExtraEntrances = i; break;
				case "entranceSpacing": m_fEntranceSpacing = f; break;
				case "entranceTol": m_fEntranceTolerance = f; break;
				case "eStair": m_bEntranceStaircase = B(v); break;
				case "eHole": m_bEntranceHole = B(v); break;
				case "eRocky": m_bEntranceRocky = B(v); break;
				case "eHill": m_bEntranceHillCrawl = B(v); break;
				case "masksDoor": m_bMasksAtDoorways = B(v); break;
				case "masksAll": m_bMasksAtAllJoints = B(v); break;
				case "avoid": m_bAvoidExisting = B(v); break;
				case "avoidWorld": m_bAvoidWorld = B(v); break;
				case "ignorePlants": m_bIgnorePlants = B(v); break;
				case "blockers": m_bLightBlockers = B(v); break;
				case "maxRun": m_fMaxStraightRun = f; break;
				case "kit": m_iKit = i; break;
				case "splineTol": m_fSplineTolerance = f; break;
				case "dockMove": m_fDockMove = f; break;
				case "dockTurn": m_fDockTurn = f; break;
				case "dockRise": m_fDockRise = f; break;
				case "timber": m_bTimber = B(v); break;
				case "lampEvery": m_iLampEvery = i; break;
			}
		}
	}
}

//! One piece in a planned layout
class GZ_TunnelPlaced
{
	int m_iPiece;
	vector m_vPos;
	float m_fYaw;
	bool m_bSolid = true;		// masks aren't
	vector m_vCentre;			// its box, for overlap checks
	vector m_vHalf;
	float m_fLowY;
	float m_fHighY;
	int m_iPin = -1;			// connect mode: a pinned entrance already in the world (the plugin doesn't place it; it may be moved)
}

//! A socket nobody has attached to yet
class GZ_TunnelOpen
{
	vector m_vPos;
	vector m_vDir;
	int m_iSize;
	int m_iRole;
	int m_iOwner;
	int m_iBranch;
	bool m_bGrow = true;		// false: close it off (side doors not taken)
}

class GZ_TunnelBranch
{
	bool m_bMain;
	float m_fLength;
	float m_fBudget;
	float m_fBearing;
	float m_fSinceRoom;
	float m_fRun;			// metres since the last piece that breaks the line of sight
	int m_iFromEntrance;

	// Following a spline (m_iPath >= 0): how far along it, the next of its points to reach, and what that point said
	int m_iPath = -1;
	float m_fPathS;
	int m_iNextMark;
	bool m_bNoTurns;
	bool m_bPathEnded;
	int m_iPieces;

	// Connect mode: the pinned entrance this branch is heading for, how far its open end is from it, and how the approach goes
	int m_iPin = -1;
	float m_fTargetDist = -1;
	int m_iApproach;
	int m_iStuck;
	bool m_bDocked;
}

//! One state of the search for a way to a pinned entrance: where an open end would be after some pieces
class GZ_TunnelApproach
{
	vector m_vPos;
	vector m_vDir;
	float m_fRun;
	int m_iDepth;
	int m_iFirstPiece;
	int m_iFirstSocket;
	float m_fCost;
	float m_fNudge;
}

//! A box of something already in the world to keep clear of
class GZ_TunnelObstacle : GZ_TunnelPlaced
{
	string m_sName;
}

class GZ_TunnelLayout
{
	int m_iSeed;
	ref array<ref GZ_TunnelPlaced> m_aPlaced = {};
	float m_fLength;
	float m_fFreeLength;		// the part not on a planned route (the maze round the routes in connect mode)
	int m_iRooms;
	int m_iEntrances;
	int m_iCaps;
	int m_iForcedCaps;
	int m_iOpenLeft;
	int m_iLevelChanges;
	int m_iMasks;
	float m_fCost;
	ref array<vector> m_aEntrancePoints = {};	// where the new entrances' openings meet the surface, for cutting holes
	int m_iFailReach;
	int m_iFailCover;
	int m_iFailOverlap;
	int m_iFailObstacle;
	int m_iFailWorld;
	int m_iRefusals;
	ref array<string> m_aRefused = {};

	// Following splines
	bool m_bSpline;
	float m_fSplineMissed;		// metres of the splines not reached
	int m_iMarksPlaced;
	int m_iMarksFailed;
	ref array<string> m_aMarkLog = {};

	// Connect mode: one entry per pinned entrance
	int m_iPinned;
	int m_iDocked;
	ref array<ref GZ_TunnelDocking> m_aDockings = {};

	string Refusals()
	{
		return string.Format("pieces refused: %1 too far from the start, %2 not enough earth over them, %3 into this network, %4 into tunnels already in the world, %5 into other things in the world (cliffs, rocks, buildings)", m_iFailReach, m_iFailCover, m_iFailOverlap, m_iFailObstacle, m_iFailWorld);
	}

	string Summary()
	{
		string text = string.Format("seed %1: %2 pieces, %3 m of tunnel, %4 rooms, %5 extra entrances, %6 dead ends (%7 forced), %8 level changes, %9 left open", m_iSeed, m_aPlaced.Count(), Math.Round(m_fLength), m_iRooms, m_iEntrances, m_iCaps, m_iForcedCaps, m_iLevelChanges, m_iOpenLeft);
		text += string.Format(", %1 masks", m_iMasks);
		if (m_bSpline)
			text += string.Format("; spline: %1 m not reached, %2 point pieces placed, %3 not", Math.Round(m_fSplineMissed), m_iMarksPlaced, m_iMarksFailed);

		if (m_iPinned > 0)
			text += string.Format("; connect: %1 of %2 other entrances docked", m_iDocked, m_iPinned);

		return text;
	}

	//! One line per pinned entrance: connected (and how far it was moved) or why not
	string DockingText()
	{
		string text = "";
		foreach (GZ_TunnelDocking dock : m_aDockings)
		{
			text += dock.Describe() + "\n";
		}

		return text;
	}
}

class GZ_TunnelGrower
{
	protected static const float OVERLAP_MARGIN = 0.25;
	protected static const int MOST_PIECES = 3000;

	protected GZ_TunnelCatalog m_Catalog;
	protected GZ_TunnelGenSettings m_Set;
	protected WorldEditorAPI m_Api;
	protected ref array<ref GZ_TunnelObstacle> m_aObstacles;
	protected BaseWorld m_World;
	protected ref array<IEntity> m_aIgnore = {};
	protected IEntity m_LastHit;
	protected ref RandomGenerator m_Rand = new RandomGenerator();
	protected ref GZ_TunnelLayout m_Layout;
	protected ref array<ref GZ_TunnelOpen> m_aOpen = {};
	protected ref array<ref GZ_TunnelBranch> m_aBranches = {};
	protected ref array<vector> m_aEntrances = {};
	protected vector m_vStart;
	protected float m_fRouteExtent;
	protected bool m_bStartIsEntrance;
	protected int m_iStartPlaced;

	// Indices into the catalog, by what they're for
	protected ref array<int> m_aCorridor = {};
	protected ref array<int> m_aRooms = {};
	protected bool m_bDeadEndRoom;		// while a room is being put at a dead end: its other openings are closed off
	protected ref array<int> m_aEntrancePieces = {};
	protected int m_aCap[5];		// per opening size (GZ_TunnelSize S, C, P, -, K); the doorframe size D has none
	protected ref array<int> m_aVariedEnds = {};	// Plug_HardRock, Plug_Collapse, Plug_DigFace of every size
	protected int m_aDoorway[5];
	protected int m_aMask[5];
	protected int m_iDoorCap = -1;

	// Splines to follow (none: grow freely, as always)
	protected static const float LOOKAHEAD = 6;		// steer at the spline this far ahead of where a piece comes out
	protected static const float MARK_REACH = 2;		// a spline point counts as reached this far before it
	protected static const float END_REACH = 2.5;		// and the spline's end this far before it
	protected ref array<ref GZ_TunnelSplinePath> m_aPaths = {};
	protected bool m_bSplineMode;

	// Connect mode: the pinned entrances (in the layout from the start, at placed index 1 + their own), the one a step is
	// heading for (its box doesn't count as in the way then), and the branch spline a junction is being placed for
	protected ref array<ref GZ_TunnelPin> m_aPins = {};
	protected ref array<int> m_aPinPlaced = {};
	protected int m_iSkipPlaced = -1;
	protected int m_iPendingChild = -1;
	protected static const float APPROACH_RANGE = 26;	// within this of the target's socket the approach search takes over
	protected static const int APPROACH_DEPTH = 10;		// pieces it looks ahead
	protected static const int APPROACH_WIDTH = 60;		// states kept per piece of lookahead
	protected static const int MOST_APPROACH = 30;		// approach pieces before giving up on an entrance

	//------------------------------------------------------------------------------------------------
	void GZ_TunnelGrower(GZ_TunnelCatalog catalog, GZ_TunnelGenSettings settings, WorldEditorAPI api, array<ref GZ_TunnelObstacle> obstacles)
	{
		m_Catalog = catalog;
		m_Set = settings;
		m_Api = api;
		m_aObstacles = obstacles;
		for (int s = 0; s < 5; s++)
		{
			m_aCap[s] = -1;
			m_aDoorway[s] = -1;
			m_aMask[s] = -1;
		}

		foreach (int index, GZ_TunnelPieceDef piece : m_Catalog.m_aPieces)
		{
			// karez pieces (size K) take part like every other size (user 2026-12-22): they join only K openings, so a karez run
			// grows only from a karez piece, and Trans_K_C (a transition, weight 0) is placed by hand. No _Sup variants: never timbered

			switch (piece.m_iKind)
			{
				case GZ_TunnelKind.ROOM:
				{
					if (m_Set.m_bLargeRooms || !piece.IsLarge())
						m_aRooms.Insert(index);

					break;
				}
				case GZ_TunnelKind.ENTRANCE:
				{
					if (EntranceAllowed(piece.m_sName))
						m_aEntrancePieces.Insert(index);

					break;
				}
				case GZ_TunnelKind.CAP:
				{
					// Plug_* (also C_ and P_) and Cave_Plug_* never become the plain cap of their size: that is End / C_End / P_End / K_Well
					if (PerSize(piece.m_iSize) && !piece.m_sName.Contains("Plug_"))
						m_aCap[piece.m_iSize] = index;
					else if (piece.m_sName.Contains("Plug_HardRock") || piece.m_sName.Contains("Plug_Collapse") || piece.m_sName.Contains("Plug_DigFace"))
						m_aVariedEnds.Insert(index);

					break;
				}
				case GZ_TunnelKind.DOORWAY:
				{
					if (PerSize(piece.m_iSize))
						m_aDoorway[piece.m_iSize] = index;

					break;
				}
				case GZ_TunnelKind.DOORCAP:
				{
					m_iDoorCap = index;
					break;
				}
				case GZ_TunnelKind.MASK:
				{
					if (PerSize(piece.m_iSize))
						m_aMask[piece.m_iSize] = index;

					break;
				}
				default:
				{
					m_aCorridor.Insert(index);
				}
			}
		}
	}

	//------------------------------------------------------------------------------------------------
	protected bool EntranceAllowed(string name)
	{
		if (name == "Entrance_Floor_Staircase")
			return m_Set.m_bEntranceStaircase;

		if (name == "Entrance_Floor_Hole")
			return m_Set.m_bEntranceHole;

		if (name == "Entrance_Rocky")
			return m_Set.m_bEntranceRocky;

		if (name == "Entrance_Hill_Crawl")
			return m_Set.m_bEntranceHillCrawl;

		return false;
	}

	//================================================================================================
	// Space: yaw-only transforms
	//================================================================================================

	//------------------------------------------------------------------------------------------------
	//! A local vector turned by a yaw, the same way the engine turns an entity (forward +Z goes to sin, cos)
	static vector Rot(vector v, float yaw)
	{
		float r = yaw * Math.DEG2RAD;
		float c = Math.Cos(r);
		float s = Math.Sin(r);
		return Vector(v[0] * c + v[2] * s, v[1], -v[0] * s + v[2] * c);
	}

	//------------------------------------------------------------------------------------------------
	static float YawOf(vector dir)
	{
		return Math.Atan2(dir[0], dir[2]) * Math.RAD2DEG;
	}

	//------------------------------------------------------------------------------------------------
	//! Where a piece goes so that its socket meets an open socket, facing it
	static void Attach(vector openPos, vector openDir, GZ_TunnelSocketDef socket, out vector pos, out float yaw)
	{
		yaw = YawOf(-openDir) - YawOf(socket.m_vDir);
		yaw = yaw - 360 * Math.Round(yaw / 360);
		pos = openPos - Rot(socket.m_vPos, yaw);
	}

	//------------------------------------------------------------------------------------------------
	protected GZ_TunnelPlaced MakePlaced(int pieceIndex, vector pos, float yaw)
	{
		GZ_TunnelPieceDef piece = m_Catalog.m_aPieces[pieceIndex];
		GZ_TunnelPlaced placed = new GZ_TunnelPlaced();
		placed.m_iPiece = pieceIndex;
		placed.m_vPos = pos;
		placed.m_fYaw = yaw;
		placed.m_bSolid = piece.m_iKind != GZ_TunnelKind.MASK;
		vector mid = (piece.m_vMin + piece.m_vMax) * 0.5;
		vector half = (piece.m_vMax - piece.m_vMin) * 0.5;
		placed.m_vCentre = pos + Rot(mid, yaw);
		placed.m_vHalf = Vector(Math.Max(half[0] - OVERLAP_MARGIN, 0.05), half[1], Math.Max(half[2] - OVERLAP_MARGIN, 0.05));
		placed.m_fLowY = pos[1] + piece.m_vMin[1] + OVERLAP_MARGIN;
		placed.m_fHighY = pos[1] + piece.m_vMax[1] - OVERLAP_MARGIN;
		return placed;
	}

	//------------------------------------------------------------------------------------------------
	//! Do two placed pieces' boxes overlap (turned boxes, tested on the ground plane, then in height)
	protected bool Overlaps(GZ_TunnelPlaced a, GZ_TunnelPlaced b)
	{
		if (a.m_fHighY < b.m_fLowY || b.m_fHighY < a.m_fLowY)
			return false;

		vector axA = Rot("1 0 0", a.m_fYaw);
		vector azA = Rot("0 0 1", a.m_fYaw);
		vector axB = Rot("1 0 0", b.m_fYaw);
		vector azB = Rot("0 0 1", b.m_fYaw);
		vector between = b.m_vCentre - a.m_vCentre;
		between[1] = 0;
		array<vector> axes = {axA, azA, axB, azB};
		foreach (vector axis : axes)
		{
			float rA = a.m_vHalf[0] * Math.AbsFloat(vector.Dot(axA, axis)) + a.m_vHalf[2] * Math.AbsFloat(vector.Dot(azA, axis));
			float rB = b.m_vHalf[0] * Math.AbsFloat(vector.Dot(axB, axis)) + b.m_vHalf[2] * Math.AbsFloat(vector.Dot(azB, axis));
			if (Math.AbsFloat(vector.Dot(between, axis)) > rA + rB)
				return false;
		}

		return true;
	}

	//------------------------------------------------------------------------------------------------
	protected GZ_TunnelObstacle HitsObstacle(GZ_TunnelPlaced placed)
	{
		if (!m_aObstacles)
			return null;

		foreach (GZ_TunnelObstacle obstacle : m_aObstacles)
		{
			if (Overlaps(placed, obstacle))
				return obstacle;
		}

		return null;
	}

	//------------------------------------------------------------------------------------------------
	//! What the world check leaves out: the start piece and whatever is about to be replaced
	void SetWorld(BaseWorld world, array<IEntity> ignore)
	{
		m_World = world;
		m_aIgnore.Clear();
		if (ignore)
			m_aIgnore.Copy(ignore);
	}

	//------------------------------------------------------------------------------------------------
	//! Splines to follow, built and linked (paths[0] starts at the start piece). None or empty: grow freely
	void SetPaths(array<ref GZ_TunnelSplinePath> paths)
	{
		m_aPaths.Clear();
		if (paths)
		{
			foreach (GZ_TunnelSplinePath path : paths)
			{
				m_aPaths.Insert(path);
			}
		}

		m_bSplineMode = !m_aPaths.IsEmpty();
	}

	//------------------------------------------------------------------------------------------------
	//! Connect mode: how far the planned routes reach from the start (free branches may go that much further)
	protected void MeasureRoutes()
	{
		m_fRouteExtent = 0;
		foreach (GZ_TunnelSplinePath path : m_aPaths)
		{
			foreach (vector point : path.m_aPoints)
			{
				m_fRouteExtent = Math.Max(m_fRouteExtent, vector.DistanceXZ(point, m_vStart));
			}
		}
	}

	//------------------------------------------------------------------------------------------------
	//! Entrances already in the world that the routes (SetPaths: each with its m_iPin) end at. None: not connect mode
	void SetPins(array<ref GZ_TunnelPin> pins)
	{
		m_aPins.Clear();
		if (pins)
		{
			foreach (GZ_TunnelPin pin : pins)
			{
				m_aPins.Insert(pin);
			}
		}
	}

	//------------------------------------------------------------------------------------------------
	protected bool WorldFilter(notnull IEntity e, vector start = "0 0 0", vector dir = "0 0 0")
	{
		IEntity root = e.GetRootParent();
		if (m_aIgnore.Contains(e) || (root && m_aIgnore.Contains(root)))
			return false;

		// What hangs on a tunnel piece (the cliff of a TT_*_Entry_Cliff and its stones) belongs to it: the network may run under it
		if (root && root != e)
		{
			EntityPrefabData rootData = root.GetPrefabData();
			if (rootData && m_Catalog.IndexOfPrefab(rootData.GetPrefabName()) >= 0)
				return false;
		}

		if (m_Set.m_bIgnorePlants && Tree.Cast(e))
			return false;

		EntityPrefabData data = e.GetPrefabData();
		if (data)
		{
			string name = data.GetPrefabName();
			// Tunnel pieces have their own check; plants don't reach underground
			if (m_Catalog.IndexOfPrefab(name) >= 0)
				return false;

			name.ToLower();
			if (m_Set.m_bIgnorePlants && (name.Contains("vegetation") || name.Contains("/plant") || name.Contains("grass")))
				return false;
		}

		return true;
	}

	//------------------------------------------------------------------------------------------------
	//! Does anything solid in the world (cliffs, rocks, buildings, not the ground) reach into the piece's box. Uses the
	//! real collision, so a tunnel can go under an overhang or close by a rock
	protected IEntity WorldHit(GZ_TunnelPlaced placed)
	{
		if (!m_World || !m_Set.m_bAvoidWorld)
			return null;

		TraceOBB box = new TraceOBB();
		vector axes[4];
		Math3D.AnglesToMatrix(Vector(placed.m_fYaw, 0, 0), axes);
		box.Mat[0] = axes[0];
		box.Mat[1] = axes[1];
		box.Mat[2] = axes[2];
		float midY = (placed.m_fLowY + placed.m_fHighY) * 0.5;
		float halfY = Math.Max((placed.m_fHighY - placed.m_fLowY) * 0.5, 0.05);
		box.Start = Vector(placed.m_vCentre[0], midY, placed.m_vCentre[2]);
		box.Mins = Vector(-placed.m_vHalf[0], -halfY, -placed.m_vHalf[2]);
		box.Maxs = Vector(placed.m_vHalf[0], halfY, placed.m_vHalf[2]);
		box.Flags = TraceFlags.ENTS;
		box.LayerMask = EPhysicsLayerPresets.Main;
		if (m_World.TracePosition(box, WorldFilter) < 0)
			return box.TraceEnt;

		return null;
	}

	//------------------------------------------------------------------------------------------------
	//! Earth over the top of a piece: the least, over the piece's real roof (measured into the catalog every metre) if
	//! known, otherwise over its box (the corners and the middle, at the box's top)
	protected float CoverOver(GZ_TunnelPlaced placed)
	{
		GZ_TunnelPieceDef piece = m_Catalog.m_aPieces[placed.m_iPiece];
		if (!piece.m_aTops.IsEmpty())
		{
			float lowest = 100000;
			foreach (vector roof : piece.m_aTops)
			{
				vector over = placed.m_vPos + Rot(roof, placed.m_fYaw);
				lowest = Math.Min(lowest, m_Api.GetTerrainSurfaceY(over[0], over[2]) - over[1]);
			}

			return lowest;
		}

		float top = placed.m_vPos[1] + piece.m_vMax[1];
		float least = 100000;
		for (int corner = 0; corner < 5; corner++)
		{
			vector local = (piece.m_vMin + piece.m_vMax) * 0.5;
			if (corner < 4)
			{
				local[0] = piece.m_vMin[0];
				if (corner == 1 || corner == 2)
					local[0] = piece.m_vMax[0];

				local[2] = piece.m_vMin[2];
				if (corner >= 2)
					local[2] = piece.m_vMax[2];
			}

			vector at = placed.m_vPos + Rot(local, placed.m_fYaw);
			least = Math.Min(least, m_Api.GetTerrainSurfaceY(at[0], at[2]) - top);
		}

		return least;
	}

	//------------------------------------------------------------------------------------------------
	//! Can this piece go here: nothing of ours or the world's in the way (except the pieces it joins), within reach of
	//! the start, and enough earth over it
	protected bool Fits(GZ_TunnelPlaced placed, array<int> except, float needCover)
	{
		string name = m_Catalog.m_aPieces[placed.m_iPiece].m_sName;
		// (following a spline, the spline says how far it goes)
		float away = vector.DistanceXZ(placed.m_vCentre, m_vStart);
		float reachLimit = m_Set.m_fMaxReach;
		if (!m_aPins.IsEmpty())
			reachLimit += m_fRouteExtent;

		if ((!m_bSplineMode || !m_aPins.IsEmpty()) && away > reachLimit)
		{
			m_Layout.m_iFailReach++;
			Refused(string.Format("%1 at %2: %3 m from the start, more than the reach", name, placed.m_vPos, Math.Round(away)));
			return false;
		}

		if (needCover > -1000)
		{
			float cover = CoverOver(placed);
			if (cover < needCover)
			{
				m_Layout.m_iFailCover++;
				Refused(string.Format("%1 at %2: %3 m of earth over it, needs %4", name, placed.m_vPos, cover.ToString(5, 2), needCover.ToString(4, 2)));
				return false;
			}
		}

		foreach (int index, GZ_TunnelPlaced other : m_Layout.m_aPlaced)
		{
			if (!other.m_bSolid || except.Contains(index) || index == m_iSkipPlaced)
				continue;

			if (Overlaps(placed, other))
			{
				m_Layout.m_iFailOverlap++;
				Refused(string.Format("%1 at %2: runs into %3 of this network", name, placed.m_vPos, m_Catalog.m_aPieces[other.m_iPiece].m_sName));
				return false;
			}
		}

		GZ_TunnelObstacle hit = HitsObstacle(placed);
		if (hit)
		{
			m_Layout.m_iFailObstacle++;
			Refused(string.Format("%1 at %2: runs into %3 already in the world at %4", name, placed.m_vPos, hit.m_sName, hit.m_vPos));
			return false;
		}

		IEntity thing = WorldHit(placed);
		if (thing)
		{
			m_Layout.m_iFailWorld++;
			string thingName = thing.ClassName();
			if (thing.GetPrefabData())
				thingName = thing.GetPrefabData().GetPrefabName();

			Refused(string.Format("%1 at %2: runs into %3 at %4", name, placed.m_vPos, thingName, thing.GetOrigin()));
			return false;
		}

		return true;
	}

	//------------------------------------------------------------------------------------------------
	//! The first few refusals of a layout go in the log, so it's clear what's stopping it
	protected void Refused(string why)
	{
		m_Layout.m_iRefusals++;
		if (m_Layout.m_iRefusals <= 12)
			m_Layout.m_aRefused.Insert(why);
	}

	//------------------------------------------------------------------------------------------------
	protected int Add(GZ_TunnelPlaced placed)
	{
		m_Layout.m_aPlaced.Insert(placed);
		return m_Layout.m_aPlaced.Count() - 1;
	}

	//------------------------------------------------------------------------------------------------
	protected void Mask(int size, vector pos, vector dir)
	{
		if (!PerSize(size) || m_aMask[size] < 0)
			return;

		Add(MakePlaced(m_aMask[size], pos, YawOf(dir)));
		m_Layout.m_iMasks++;
	}

	//------------------------------------------------------------------------------------------------
	//! The open sockets a placed piece adds, all but the one it was attached by
	protected void OpenSockets(int placedIndex, int except, int branch)
	{
		GZ_TunnelPlaced placed = m_Layout.m_aPlaced[placedIndex];
		GZ_TunnelPieceDef piece = m_Catalog.m_aPieces[placed.m_iPiece];
		foreach (int s, GZ_TunnelSocketDef socket : piece.m_aSockets)
		{
			if (s == except)
				continue;

			GZ_TunnelOpen open = new GZ_TunnelOpen();
			open.m_vPos = placed.m_vPos + Rot(socket.m_vPos, placed.m_fYaw);
			open.m_vDir = Rot(socket.m_vDir, placed.m_fYaw);
			open.m_iSize = socket.m_iSize;
			open.m_iRole = socket.m_iRole;
			open.m_iOwner = placedIndex;
			open.m_iBranch = branch;
			m_aOpen.Insert(open);
		}
	}

	//------------------------------------------------------------------------------------------------
	protected int NewBranch(bool main, float bearing, int fromEntrance)
	{
		GZ_TunnelBranch branch = new GZ_TunnelBranch();
		branch.m_bMain = main;
		branch.m_fBearing = bearing;
		branch.m_iFromEntrance = fromEntrance;
		branch.m_fBudget = m_Rand.RandFloatXY(m_Set.m_fSideBranchMin, Math.Max(m_Set.m_fSideBranchMax, m_Set.m_fSideBranchMin));
		m_aBranches.Insert(branch);
		return m_aBranches.Count() - 1;
	}

	//================================================================================================
	// Growing
	//================================================================================================

	//------------------------------------------------------------------------------------------------
	//! A whole layout from one seed, starting at a piece already in the world
	GZ_TunnelLayout Grow(int seed, int startPiece, vector startPos, float startYaw)
	{
		m_Rand.SetSeed(seed);
		m_Layout = new GZ_TunnelLayout();
		m_Layout.m_iSeed = seed;
		m_aOpen.Clear();
		m_aBranches.Clear();
		m_aEntrances.Clear();
		m_vStart = startPos;
		MeasureRoutes();

		// The start piece is already there: it's only in the layout so nothing grows back into it
		GZ_TunnelPlaced start = MakePlaced(startPiece, startPos, startYaw);
		m_iStartPlaced = Add(start);
		GZ_TunnelPieceDef startDef = m_Catalog.m_aPieces[startPiece];
		bool startIsEntrance = startDef.m_iKind == GZ_TunnelKind.ENTRANCE;
		m_bStartIsEntrance = startIsEntrance;
		if (startIsEntrance)
			m_aEntrances.Insert(startPos);

		// Connect mode: the other entrances are in the world too. In the layout from the start, at their own poses, so
		// nothing grows into them; they aren't opened for growth
		m_aPinPlaced.Clear();
		m_iSkipPlaced = -1;
		m_iPendingChild = -1;
		foreach (int pinIndex, GZ_TunnelPin pin : m_aPins)
		{
			GZ_TunnelPlaced pinned = MakePlaced(pin.m_iPiece, pin.m_vPos, pin.m_fYaw);
			pinned.m_iPin = pinIndex;
			m_aPinPlaced.Insert(Add(pinned));
			GZ_TunnelDocking docking = new GZ_TunnelDocking();
			docking.m_sName = pin.m_sName;
			docking.m_Src = pin.m_Src;
			docking.m_vFrom = pin.m_vPos;
			docking.m_fFromYaw = pin.m_fYaw;
			docking.m_vPos = pin.m_vPos;
			docking.m_fYaw = pin.m_fYaw;
			docking.m_sWhy = "no route reached it";
			if (!pin.m_sSkip.IsEmpty())
				docking.m_sWhy = pin.m_sSkip;

			m_Layout.m_aDockings.Insert(docking);
		}

		m_Layout.m_iPinned = m_aPins.Count();
		m_Layout.m_bSpline = m_bSplineMode;
		foreach (GZ_TunnelSplinePath unclaimed : m_aPaths)
		{
			unclaimed.m_bClaimed = false;
		}

		// The main way leaves by the first socket; following a spline, by the one that leads onto it
		int mainSocket = 0;
		if (m_bSplineMode)
			mainSocket = StartSocket(startDef, startPos, startYaw);

		foreach (int s, GZ_TunnelSocketDef socket : startDef.m_aSockets)
		{
			vector dir = Rot(socket.m_vDir, startYaw);
			// Whatever the start piece, right by it the tunnel may be shallow, and has to get deeper as it goes
			int fromEntrance = 0;
			bool isMain = s == mainSocket;

			int branch = NewBranch(isMain, YawOf(dir), fromEntrance);
			GZ_TunnelOpen open = new GZ_TunnelOpen();
			open.m_vPos = startPos + Rot(socket.m_vPos, startYaw);
			if (m_bSplineMode)
			{
				// The main spline from the main socket; a branch spline that starts by another socket from that one
				int path = -1;
				if (isMain)
				{
					path = 0;
					m_aPaths[0].m_bClaimed = true;
				}
				else
				{
					path = ClaimChild(0, open.m_vPos, dir);
				}

				StartPath(m_aBranches[branch], path);
				open.m_bGrow = path >= 0;
			}
			else
			{
				open.m_bGrow = isMain || m_Rand.RandFloat01() < m_Set.m_fBranchChance;
			}

			open.m_vDir = dir;
			open.m_iSize = socket.m_iSize;
			open.m_iRole = socket.m_iRole;
			open.m_iOwner = m_iStartPlaced;
			open.m_iBranch = branch;
			m_aOpen.Insert(open);
		}

		while (!m_aOpen.IsEmpty() && m_Layout.m_aPlaced.Count() < MOST_PIECES)
		{
			// The main way on first, so the length goes where it should; then side branches in the order they opened
			int pick = 0;
			foreach (int o, GZ_TunnelOpen candidate : m_aOpen)
			{
				if (m_aBranches[candidate.m_iBranch].m_bMain && candidate.m_bGrow)
				{
					pick = o;
					break;
				}
			}

			GZ_TunnelOpen next = m_aOpen[pick];
			m_aOpen.Remove(pick);
			Handle(next);
		}

		m_Layout.m_iOpenLeft = m_aOpen.Count();
		if (m_bSplineMode)
			SplineMissed();

		Score();
		return m_Layout;
	}

	//------------------------------------------------------------------------------------------------
	protected void Handle(GZ_TunnelOpen open)
	{
		if (open.m_iRole == GZ_TunnelRole.DOOR)
		{
			HandleDoor(open);
			return;
		}

		if (open.m_iRole != GZ_TunnelRole.PATH)
			return;

		GZ_TunnelBranch branch = m_aBranches[open.m_iBranch];
		if (branch.m_iPath >= 0 && open.m_bGrow)
		{
			HandleSpline(open, branch);
			return;
		}

		bool done = GrowLength() >= m_Set.m_fTargetLength || !open.m_bGrow;
		if (!branch.m_bMain && branch.m_fLength >= branch.m_fBudget)
			done = true;

		if (done)
		{
			EndHere(open, false);
			return;
		}

		// A room, when it's been long enough since the last
		if (m_Layout.m_iRooms < m_Set.m_iMaxRooms && branch.m_fSinceRoom >= m_Set.m_fRoomSpacing && m_Rand.RandFloat01() < 0.5)
		{
			if (TryRoom(open, branch))
				return;
		}

		if (TryCorridor(open, branch))
			return;

		// Nothing fits here: a room might, as it goes somewhere else entirely
		if (m_Layout.m_iRooms < m_Set.m_iMaxRooms && TryRoom(open, branch))
			return;

		EndHere(open, true);
	}

	//================================================================================================
	// Following a spline
	//================================================================================================

	//------------------------------------------------------------------------------------------------
	//! Of the start piece's openings, the one that leads onto the main spline
	protected int StartSocket(GZ_TunnelPieceDef startDef, vector startPos, float startYaw)
	{
		GZ_TunnelSplinePath path = m_aPaths[0];
		vector ahead = path.At(Math.Min(LOOKAHEAD, path.m_fLength));
		int best = 0;
		float bestScore = -100000;
		foreach (int s, GZ_TunnelSocketDef socket : startDef.m_aSockets)
		{
			if (socket.m_iRole != GZ_TunnelRole.PATH)
				continue;

			vector pos = startPos + Rot(socket.m_vPos, startYaw);
			vector dir = Rot(socket.m_vDir, startYaw);
			vector to = ahead - pos;
			to[1] = 0;
			float along = 0;
			float len = to.Length();
			if (len > 0.01)
				along = vector.Dot(dir, to) / len;

			float score = along - 0.1 * vector.DistanceXZ(pos, path.First());
			if (score > bestScore)
			{
				bestScore = score;
				best = s;
			}
		}

		return best;
	}

	//------------------------------------------------------------------------------------------------
	protected void StartPath(GZ_TunnelBranch branch, int path)
	{
		if (path < 0)
			return;

		branch.m_iPath = path;
		branch.m_fPathS = 0;
		branch.m_iNextMark = 0;
		branch.m_bNoTurns = false;
		branch.m_bPathEnded = false;
		branch.m_iPieces = 0;
		branch.m_iPin = -1;
		branch.m_fTargetDist = -1;
		branch.m_iApproach = 0;
		branch.m_iStuck = 0;
		branch.m_bDocked = false;
		if (m_aPaths[path].m_iPin >= 0 && m_aPaths[path].m_iPin < m_aPins.Count())
			branch.m_iPin = m_aPaths[path].m_iPin;
	}

	//------------------------------------------------------------------------------------------------
	//! A branch spline of this path that starts near an opening facing its way, not taken yet: it's taken
	protected int ClaimChild(int parent, vector pos, vector dir)
	{
		float radius = Math.Max(8, m_Set.m_fSplineTolerance * 3);
		int best = -1;
		float bestDist = radius;
		foreach (int p, GZ_TunnelSplinePath path : m_aPaths)
		{
			if (path.m_iParent != parent || path.m_bClaimed || p == 0)
				continue;

			float d = vector.DistanceXZ(path.First(), pos);
			vector ahead = path.At(Math.Min(LOOKAHEAD, path.m_fLength)) - pos;
			ahead[1] = 0;
			if (ahead.Length() > 0.5 && vector.Dot(ahead, dir) < 0)
				continue;

			if (d < bestDist)
			{
				bestDist = d;
				best = p;
			}
		}

		if (best >= 0)
			m_aPaths[best].m_bClaimed = true;

		return best;
	}

	//------------------------------------------------------------------------------------------------
	//! Side openings: following splines nothing grows off them (unless a branch spline claims them); otherwise by chance
	protected bool SideGrows()
	{
		// (following splines nothing grows off the side, but in connect mode the maze round the routes does)
		if (m_bSplineMode && m_aPins.IsEmpty())
			return false;

		return m_Rand.RandFloat01() < m_Set.m_fBranchChance;
	}

	//------------------------------------------------------------------------------------------------
	//! Length counted against "Max length" for free growth: all of it, but in connect mode only the maze round the routes
	protected float GrowLength()
	{
		if (m_aPins.IsEmpty())
			return m_Layout.m_fLength;

		return m_Layout.m_fFreeLength;
	}

	//------------------------------------------------------------------------------------------------
	//! A dead end that grows freely: anywhere when not following splines, off the routes in connect mode
	protected bool FreeEnd(GZ_TunnelOpen open)
	{
		if (!m_bSplineMode)
			return true;

		return !m_aPins.IsEmpty() && open.m_iBranch >= 0 && m_aBranches[open.m_iBranch].m_iPath < 0;
	}

	//------------------------------------------------------------------------------------------------
	protected bool IsTurn(int kind)
	{
		return kind == GZ_TunnelKind.TURN || kind == GZ_TunnelKind.UTURN || kind == GZ_TunnelKind.UPTURN;
	}

	//------------------------------------------------------------------------------------------------
	//! The next piece on a branch that follows a spline: what the spline's point asks for when one is reached, the end of
	//! the tunnel at the spline's end, and otherwise the usual pieces, steered toward the spline
	protected void HandleSpline(GZ_TunnelOpen open, GZ_TunnelBranch branch)
	{
		GZ_TunnelSplinePath path = m_aPaths[branch.m_iPath];
		// Connect mode: this route ends at a pinned entrance, which it docks with instead of just stopping
		bool connect = branch.m_iPin >= 0;
		if (branch.m_bPathEnded)
		{
			EndHere(open, false);
			return;
		}

		// Lost (wandering without getting along it): give up on it
		if (branch.m_iPieces > path.m_fLength / 1.5 + 40)
		{
			if (connect)
				m_Layout.m_aDockings[branch.m_iPin].m_sWhy = "the tunnel wandered off the route before getting there";

			EndHere(open, true);
			return;
		}

		Track(open, branch, path);
		bool atEnd = !connect && branch.m_fPathS >= path.m_fLength - END_REACH;
		if (connect)
			branch.m_fTargetDist = vector.DistanceXZ(open.m_vPos, m_aPins[branch.m_iPin].m_vSocketPos);

		GZ_TunnelSplineMark mark = NextMark(branch, path, atEnd);
		if (mark)
		{
			if (PlaceMark(open, branch, mark))
			{
				m_Layout.m_iMarksPlaced++;
				if (atEnd)
					branch.m_bPathEnded = true;

				return;
			}

			m_Layout.m_iMarksFailed++;
		}

		// Near the pinned entrance: dock if its socket can meet this open end, otherwise steer for the pose that can
		if (connect && ConnectStep(open, branch, branch.m_iPin))
			return;

		// The end of the spline: the end of the tunnel
		if (atEnd)
		{
			EndHere(open, false);
			return;
		}

		if (m_Layout.m_iRooms < m_Set.m_iMaxRooms && branch.m_fSinceRoom >= m_Set.m_fRoomSpacing && m_Rand.RandFloat01() < 0.5)
		{
			if (TryRoom(open, branch))
				return;
		}

		if (TryCorridor(open, branch))
			return;

		if (m_Layout.m_iRooms < m_Set.m_iMaxRooms && TryRoom(open, branch))
			return;

		if (connect)
			m_Layout.m_aDockings[branch.m_iPin].m_sWhy = "the tunnel got stuck on the way (no piece fits, see the refusals)";

		EndHere(open, true);
	}

	//------------------------------------------------------------------------------------------------
	//! How far along the spline the open end has got, and the bearing to steer for (rooms pick their way on by it)
	protected void Track(GZ_TunnelOpen open, GZ_TunnelBranch branch, GZ_TunnelSplinePath path)
	{
		float lateral;
		float s = path.Project(open.m_vPos, branch.m_fPathS, 30, lateral);
		if (s > branch.m_fPathS)
			branch.m_fPathS = s;

		vector want = path.At(branch.m_fPathS + LOOKAHEAD) - open.m_vPos;
		want[1] = 0;
		if (want.Length() > 0.5)
			branch.m_fBearing = YawOf(want);
	}

	//------------------------------------------------------------------------------------------------
	//! The spline points reached now: their "no turns" applies from here, and the first that asks for a piece is returned
	protected GZ_TunnelSplineMark NextMark(GZ_TunnelBranch branch, GZ_TunnelSplinePath path, bool atEnd)
	{
		while (branch.m_iNextMark < path.m_aMarks.Count())
		{
			GZ_TunnelSplineMark mark = path.m_aMarks[branch.m_iNextMark];
			if (!atEnd && mark.m_fS > branch.m_fPathS + MARK_REACH)
				return null;

			branch.m_iNextMark++;
			if (mark.m_iAnchor >= 0)
				branch.m_bNoTurns = mark.m_bNoTurns;

			if (mark.HasPiece())
				return mark;
		}

		return null;
	}

	//------------------------------------------------------------------------------------------------
	protected void MarkLog(string text)
	{
		if (m_Layout.m_aMarkLog.Count() < 40)
			m_Layout.m_aMarkLog.Insert(text);
	}

	//------------------------------------------------------------------------------------------------
	//! The piece a spline point asks for, put on this open end (still checked like any other piece)
	protected bool PlaceMark(GZ_TunnelOpen open, GZ_TunnelBranch branch, GZ_TunnelSplineMark mark)
	{
		array<int> pool = MarkPieces(mark);
		if (pool.IsEmpty())
		{
			MarkLog(mark.Describe() + ": no such piece in this kit's catalog");
			return false;
		}

		int before = m_Layout.m_aPlaced.Count();
		int kind = m_Catalog.m_aPieces[pool[0]].m_iKind;
		bool placed = false;
		if (kind == GZ_TunnelKind.ROOM)
		{
			// A junction added for a branch route: the room's doors are chosen so one leads out onto that branch
			m_iPendingChild = mark.m_iChild;
			placed = TryRoom(open, branch, pool);
			m_iPendingChild = -1;
		}
		else if (kind == GZ_TunnelKind.ENTRANCE)
			placed = TryEntrance(open, pool);
		else if (kind == GZ_TunnelKind.CAP)
			placed = PlaceCap(open, pool);
		else if (kind == GZ_TunnelKind.DOORWAY || kind == GZ_TunnelKind.DOORCAP || kind == GZ_TunnelKind.MASK)
			placed = false;
		else
			placed = TryCorridor(open, branch, pool);

		if (!placed)
		{
			MarkLog(mark.Describe() + ": didn't fit there (see the refusals), the usual pieces carry on");
			return false;
		}

		string names = "";
		for (int i = before; i < m_Layout.m_aPlaced.Count(); i++)
		{
			GZ_TunnelPieceDef piece = m_Catalog.m_aPieces[m_Layout.m_aPlaced[i].m_iPiece];
			if (piece.m_iKind != GZ_TunnelKind.MASK)
				names += " " + piece.m_sName;
		}

		MarkLog(mark.Describe() + ": placed" + names);
		return true;
	}

	//------------------------------------------------------------------------------------------------
	//! The catalog's pieces a spline point asks for: its prefab, or all of its kind
	protected array<int> MarkPieces(GZ_TunnelSplineMark mark)
	{
		array<int> pool = {};
		if (!mark.m_sPiece.IsEmpty())
		{
			int index = m_Catalog.IndexOfPrefab(mark.m_sPiece);
			if (index >= 0)
				pool.Insert(index);

			return pool;
		}

		foreach (int i, GZ_TunnelPieceDef piece : m_Catalog.m_aPieces)
		{
			if (KindMatches(mark.m_iKind, piece) && !IsTimbered(piece))
				pool.Insert(i);
		}

		// A kit without a junction: any room
		if (pool.IsEmpty() && mark.m_iKind == GZ_TunnelSplineKind.JUNCTION)
		{
			foreach (int r, GZ_TunnelPieceDef room : m_Catalog.m_aPieces)
			{
				if (room.m_iKind == GZ_TunnelKind.ROOM)
					pool.Insert(r);
			}
		}

		return pool;
	}

	//------------------------------------------------------------------------------------------------
	//! The timbered copies of the standard pieces are never planned with: GZ_TunnelTimber swaps them in when placing
	protected bool IsTimbered(GZ_TunnelPieceDef piece)
	{
		return GZ_TunnelTimber.IsTimbered(piece.m_sName);
	}

	//------------------------------------------------------------------------------------------------
	protected bool KindMatches(int kind, GZ_TunnelPieceDef piece)
	{
		switch (kind)
		{
			case GZ_TunnelSplineKind.STRAIGHT: return piece.m_iKind == GZ_TunnelKind.STRAIGHT;
			case GZ_TunnelSplineKind.WIDE: return piece.m_iKind == GZ_TunnelKind.STRAIGHT && piece.m_sName.Contains("Wide");
			case GZ_TunnelSplineKind.NARROW: return piece.m_iKind == GZ_TunnelKind.STRAIGHT && piece.m_sName.Contains("Narrow");
			case GZ_TunnelSplineKind.TURN: return piece.m_iKind == GZ_TunnelKind.TURN;
			case GZ_TunnelSplineKind.DOGLEG: return piece.m_iKind == GZ_TunnelKind.BEND;
			case GZ_TunnelSplineKind.SLOPE: return piece.m_iKind == GZ_TunnelKind.SLOPE;
			case GZ_TunnelSplineKind.JUNCTION: return piece.m_iKind == GZ_TunnelKind.ROOM && piece.m_sName.Contains("Junction");
			case GZ_TunnelSplineKind.ROOM: return piece.m_iKind == GZ_TunnelKind.ROOM && !piece.m_sName.Contains("Junction");
			case GZ_TunnelSplineKind.CAP: return piece.m_iKind == GZ_TunnelKind.CAP;
			case GZ_TunnelSplineKind.ENTRY: return piece.m_iKind == GZ_TunnelKind.ENTRANCE;
		}

		return false;
	}

	//------------------------------------------------------------------------------------------------
	//! A dead end of these, of the open end's size
	protected bool PlaceCap(GZ_TunnelOpen open, array<int> pool)
	{
		foreach (int index : pool)
		{
			GZ_TunnelPieceDef cap = m_Catalog.m_aPieces[index];
			if (cap.m_iSize != open.m_iSize || cap.m_aSockets.IsEmpty())
				continue;

			vector pos;
			float yaw;
			GZ_TunnelGrower.Attach(open.m_vPos, open.m_vDir, cap.m_aSockets[0], pos, yaw);
			Add(MakePlaced(index, pos, yaw));
			JointMask(open);
			m_Layout.m_iCaps++;
			return true;
		}

		return false;
	}

	//------------------------------------------------------------------------------------------------
	//! How much a piece that comes out at outPos, facing outDir, keeps to the spline: facing the spline a little ahead,
	//! not wandering off sideways past the tolerance, not going back, and at the height the spline wants (or, where the
	//! spline was drawn on the ground, at the usual earth cover)
	protected float SplineWeight(GZ_TunnelOpen open, GZ_TunnelBranch branch, GZ_TunnelSplinePath path, vector outPos, vector outDir, float depthNow)
	{
		float tolerance = Math.Max(m_Set.m_fSplineTolerance, 0.5);
		float latNow;
		float sNow = path.Project(open.m_vPos, branch.m_fPathS, 30, latNow);
		float latAfter;
		float sAfter = path.Project(outPos, branch.m_fPathS, 30, latAfter);
		float w = 1;

		vector want = path.At(sAfter + LOOKAHEAD) - outPos;
		want[1] = 0;
		if (want.Length() > 0.5)
		{
			float off = (YawOf(outDir) - YawOf(want)) * Math.DEG2RAD;
			w *= Math.Max(0.03, 1 + 2.5 * Math.Cos(off)) / 3.5;
		}

		// Sideways: a little against moving away, and past the tolerance only what brings it back
		w *= 1 / (1 + 0.5 * Math.Max(latAfter - latNow, 0));
		if (latAfter > tolerance && latAfter > latNow - 0.2)
			w *= 0.05;

		if (sAfter < sNow - 0.5)
			w *= 0.2;

		float errNow;
		float errAfter;
		if (path.OnGround(sAfter))
		{
			float wantDepth = m_Set.m_fTargetCover + 1.3;
			float depthAfter = m_Api.GetTerrainSurfaceY(outPos[0], outPos[2]) - outPos[1];
			errNow = Math.AbsFloat(depthNow - wantDepth);
			errAfter = Math.AbsFloat(depthAfter - wantDepth);
		}
		else
		{
			errNow = Math.AbsFloat(open.m_vPos[1] - path.WantY(sNow));
			errAfter = Math.AbsFloat(outPos[1] - path.WantY(sAfter));
		}

		// Off the height by more than half a slope: strongly for what gets nearer, against what gets further
		float change = errAfter - errNow;
		if (errNow > 0.6)
		{
			if (change < -0.3)
				w *= 4;
			else if (change > 0.3)
				w *= 0.05;
		}
		else if (change > 0.3)
		{
			w *= 0.2;
		}

		return w;
	}

	//================================================================================================
	// Connecting entrances
	//================================================================================================

	//------------------------------------------------------------------------------------------------
	//! The pose a pinned entrance would need so its socket meets an open end (facing it), and whether that is within what it
	//! may be moved: horizontally, in turn and in height
	protected bool DockPose(GZ_TunnelPin pin, vector openPos, vector openDir, out vector newPos, out float newYaw, out float move, out float turn, out float rise)
	{
		GZ_TunnelPieceDef def = m_Catalog.m_aPieces[pin.m_iPiece];
		GZ_TunnelGrower.Attach(openPos, openDir, def.m_aSockets[pin.m_iSocket], newPos, newYaw);
		move = vector.DistanceXZ(newPos, pin.m_vPos);
		float d = newYaw - pin.m_fYaw;
		d = d - 360 * Math.Round(d / 360);
		turn = Math.AbsFloat(d);
		rise = Math.AbsFloat(newPos[1] - pin.m_vPos[1]);
		return move <= m_Set.m_fDockMove + 0.001 && turn <= m_Set.m_fDockTurn + 0.001 && rise <= m_Set.m_fDockRise + 0.001;
	}

	//------------------------------------------------------------------------------------------------
	//! How near the open end is to being docked: 0 is exact, 3 is at all three limits
	protected float NudgeOf(float move, float turn, float rise)
	{
		return move / Math.Max(m_Set.m_fDockMove, 0.01) + turn / Math.Max(m_Set.m_fDockTurn, 0.01) + rise / Math.Max(m_Set.m_fDockRise, 0.01);
	}

	//------------------------------------------------------------------------------------------------
	//! Does a pinned entrance at its new pose clear what's in the network (except the pieces it joins) and the tunnels
	//! already in the world. (Not the world check: it was put there by hand and may stand close to things.)
	protected bool PinFree(GZ_TunnelPlaced placed, array<int> except)
	{
		foreach (int index, GZ_TunnelPlaced other : m_Layout.m_aPlaced)
		{
			if (!other.m_bSolid || except.Contains(index))
				continue;

			if (Overlaps(placed, other))
				return false;
		}

		return HitsObstacle(placed) == null;
	}

	//------------------------------------------------------------------------------------------------
	//! Docks the pinned entrance on this open end if it can be moved to meet it: its pose is updated in the layout, the
	//! joint masked, and the branch ends
	protected bool TryDock(GZ_TunnelOpen open, GZ_TunnelBranch branch, int pinIndex)
	{
		GZ_TunnelPin pin = m_aPins[pinIndex];
		GZ_TunnelDocking docking = m_Layout.m_aDockings[pinIndex];
		if (docking.m_bDocked)
			return false;

		GZ_TunnelPieceDef def = m_Catalog.m_aPieces[pin.m_iPiece];
		if (def.m_aSockets[pin.m_iSocket].m_iSize != open.m_iSize)
			return false;

		vector newPos;
		float newYaw;
		float move;
		float turn;
		float rise;
		if (!DockPose(pin, open.m_vPos, open.m_vDir, newPos, newYaw, move, turn, rise))
			return false;

		GZ_TunnelPlaced placed = MakePlaced(pin.m_iPiece, newPos, newYaw);
		placed.m_iPin = pinIndex;
		int placedIndex = m_aPinPlaced[pinIndex];
		array<int> except = {open.m_iOwner, placedIndex};
		if (!PinFree(placed, except))
		{
			docking.m_sWhy = "it would run into the tunnel or something in the world at the pose that meets it";
			return false;
		}

		m_Layout.m_aPlaced[placedIndex] = placed;
		docking.m_bDocked = true;
		docking.m_vPos = newPos;
		docking.m_fYaw = newYaw;
		docking.m_fMove = move;
		docking.m_fTurn = turn;
		docking.m_fRise = rise;
		docking.m_sWhy = "";
		JointMask(open);
		branch.m_bPathEnded = true;
		branch.m_bDocked = true;
		branch.m_fPathS = m_aPaths[branch.m_iPath].m_fLength;
		m_Layout.m_iDocked++;
		return true;
	}

	//------------------------------------------------------------------------------------------------
	//! Near a pinned entrance: dock, or place the piece that leads towards a pose it can dock at. True: this open end was dealt
	//! with. False: still too far, carry on along the route.
	protected bool ConnectStep(GZ_TunnelOpen open, GZ_TunnelBranch branch, int pinIndex)
	{
		GZ_TunnelPin pin = m_aPins[pinIndex];
		if (branch.m_fTargetDist > APPROACH_RANGE)
			return false;

		// (the entrance being approached isn't something to keep clear of: it's where this is going)
		m_iSkipPlaced = m_aPinPlaced[pinIndex];
		bool handled = Approach(open, branch, pinIndex, pin);
		m_iSkipPlaced = -1;
		return handled;
	}

	//------------------------------------------------------------------------------------------------
	protected bool Approach(GZ_TunnelOpen open, GZ_TunnelBranch branch, int pinIndex, GZ_TunnelPin pin)
	{
		if (TryDock(open, branch, pinIndex))
			return true;

		GZ_TunnelDocking docking = m_Layout.m_aDockings[pinIndex];
		branch.m_iApproach++;
		if (branch.m_iApproach > MOST_APPROACH)
		{
			docking.m_sWhy = string.Format("gave up after %1 approach pieces", MOST_APPROACH);
			EndHere(open, true);
			return true;
		}

		bool docks;
		array<ref GZ_TunnelApproach> options = PlanApproach(open, branch, pin, docks);
		if (docks)
		{
			branch.m_iStuck = 0;
		}
		else
		{
			// No way to a pose it can dock at within the lookahead: steps that only get nearer; a few of those and that's it
			branch.m_iStuck++;
			if (branch.m_iStuck > 6)
			{
				docking.m_sWhy = "no sequence of pieces reaches a pose it can dock at (the allowed move, turn and height change may be too small for these pieces)";
				EndHere(open, true);
				return true;
			}
		}

		int tries = 0;
		foreach (GZ_TunnelApproach option : options)
		{
			if (tries >= 6)
				break;

			tries++;
			if (PlaceCorridor(open, branch, option.m_iFirstPiece, option.m_iFirstSocket))
				return true;
		}

		docking.m_sWhy = "no piece fits on the way to it (see the refusals)";
		EndHere(open, true);
		return true;
	}

	//------------------------------------------------------------------------------------------------
	//! How far a pose that an open end would have is from the one that meets the pinned entrance: distance, height error
	//! twice over, and the heading error (0.15 per degree)
	protected float ApproachCost(vector pos, vector dir, GZ_TunnelPin pin)
	{
		float d = YawOf(dir) - YawOf(-pin.m_vSocketDir);
		d = d - 360 * Math.Round(d / 360);
		return vector.DistanceXZ(pos, pin.m_vSocketPos) + 2 * Math.AbsFloat(pos[1] - pin.m_vSocketPos[1]) + 0.15 * Math.AbsFloat(d);
	}

	//------------------------------------------------------------------------------------------------
	//! The pieces to try first, best first: a breadth search over sequences of corridor pieces (with the straight-run rule,
	//! ignoring what's in the way: Fits decides that when one is placed) for the fewest pieces that end at a pose the
	//! pinned entrance can dock at, a few states kept per depth. docks: such a sequence was found. Otherwise the options
	//! lead to the state, after the full lookahead, that is nearest by ApproachCost.
	protected array<ref GZ_TunnelApproach> PlanApproach(GZ_TunnelOpen open, GZ_TunnelBranch branch, GZ_TunnelPin pin, out bool docks)
	{
		docks = false;
		array<ref GZ_TunnelApproach> found = {};
		array<ref GZ_TunnelApproach> layer = {};
		array<ref GZ_TunnelApproach> last = {};
		GZ_TunnelApproach root = new GZ_TunnelApproach();
		root.m_vPos = open.m_vPos;
		root.m_vDir = open.m_vDir;
		root.m_fRun = branch.m_fRun;
		layer.Insert(root);
		float rootDist = vector.DistanceXZ(open.m_vPos, pin.m_vSocketPos);
		float maxRun = m_Set.m_fMaxStraightRun;
		for (int depth = 1; depth <= APPROACH_DEPTH; depth++)
		{
			array<ref GZ_TunnelApproach> next = {};
			foreach (GZ_TunnelApproach state : layer)
			{
				foreach (int index : m_aCorridor)
				{
					GZ_TunnelPieceDef piece = m_Catalog.m_aPieces[index];
					if (piece.m_iSize != open.m_iSize || KindWeight(piece) <= 0)
						continue;

					bool breaks = BreaksSight(piece.m_iKind);
					if (!breaks && maxRun > 0 && state.m_fRun >= maxRun - 0.5)
						continue;

					foreach (int s, GZ_TunnelSocketDef socket : piece.m_aSockets)
					{
						if (socket.m_iRole != GZ_TunnelRole.PATH || socket.m_iSize != open.m_iSize)
							continue;

						int onIndex = WayOn(piece, s);
						if (onIndex < 0)
							continue;

						GZ_TunnelSocketDef onSocket = piece.m_aSockets[onIndex];
						float chord = vector.Distance(onSocket.m_vPos, socket.m_vPos);
						if (!breaks && maxRun > 0 && state.m_fRun + chord > maxRun)
							continue;

						vector pos;
						float yaw;
						GZ_TunnelGrower.Attach(state.m_vPos, state.m_vDir, socket, pos, yaw);
						vector outPos = pos + Rot(onSocket.m_vPos, yaw);
						vector outDir = Rot(onSocket.m_vDir, yaw);
						// (no use walking off from it)
						if (vector.DistanceXZ(outPos, pin.m_vSocketPos) > rootDist + 12)
							continue;

						GZ_TunnelApproach child = new GZ_TunnelApproach();
						child.m_vPos = outPos;
						child.m_vDir = outDir;
						child.m_iDepth = depth;
						if (breaks)
							child.m_fRun = 0;
						else
							child.m_fRun = state.m_fRun + chord;

						child.m_iFirstPiece = state.m_iFirstPiece;
						child.m_iFirstSocket = state.m_iFirstSocket;
						if (depth == 1)
						{
							child.m_iFirstPiece = index;
							child.m_iFirstSocket = s;
						}

						child.m_fCost = ApproachCost(outPos, outDir, pin);
						vector dockPos;
						float dockYaw;
						float move;
						float turn;
						float rise;
						if (DockPose(pin, outPos, outDir, dockPos, dockYaw, move, turn, rise))
						{
							child.m_fNudge = NudgeOf(move, turn, rise);
							found.Insert(child);
						}
						else
						{
							next.Insert(child);
						}
					}
				}
			}

			if (!found.IsEmpty())
				break;

			layer = ThinApproach(next);
			if (layer.IsEmpty())
				break;

			last = layer;
		}

		array<ref GZ_TunnelApproach> options = {};
		array<ref GZ_TunnelApproach> source = last;
		if (!found.IsEmpty())
		{
			docks = true;
			source = found;
		}

		// Best first, one entry per first piece and socket
		array<bool> taken = {};
		for (int t = 0; t < source.Count(); t++)
		{
			taken.Insert(false);
		}

		for (int pick = 0; pick < source.Count() && options.Count() < 8; pick++)
		{
			int bestAt = -1;
			float bestKey = 1000000;
			for (int i = 0; i < source.Count(); i++)
			{
				if (taken[i])
					continue;

				float key = source[i].m_fCost;
				if (docks)
					key = source[i].m_fNudge;

				if (key < bestKey)
				{
					bestKey = key;
					bestAt = i;
				}
			}

			if (bestAt < 0)
				break;

			taken[bestAt] = true;
			bool seen = false;
			foreach (GZ_TunnelApproach already : options)
			{
				if (already.m_iFirstPiece == source[bestAt].m_iFirstPiece && already.m_iFirstSocket == source[bestAt].m_iFirstSocket)
					seen = true;
			}

			if (!seen)
				options.Insert(source[bestAt]);
		}

		return options;
	}

	//------------------------------------------------------------------------------------------------
	//! A layer of search states cut down: places that are the same (to half a metre, ten degrees, the same run) keep the cheaper,
	//! then the cheapest APPROACH_WIDTH
	protected array<ref GZ_TunnelApproach> ThinApproach(array<ref GZ_TunnelApproach> states)
	{
		map<string, int> at = new map<string, int>();
		array<ref GZ_TunnelApproach> unique = {};
		foreach (GZ_TunnelApproach state : states)
		{
			string key = string.Format("%1_%2", Math.Round(state.m_vPos[0] * 2), Math.Round(state.m_vPos[2] * 2));
			key += string.Format("_%1_%2_%3", Math.Round(state.m_vPos[1] * 2), Math.Round(YawOf(state.m_vDir) / 10), Math.Round(state.m_fRun / 2));
			if (at.Contains(key))
			{
				int old = at.Get(key);
				if (state.m_fCost < unique[old].m_fCost)
					unique[old] = state;

				continue;
			}

			at.Insert(key, unique.Count());
			unique.Insert(state);
		}

		if (unique.Count() <= APPROACH_WIDTH)
			return unique;

		array<float> costs = {};
		foreach (GZ_TunnelApproach entry : unique)
		{
			costs.Insert(entry.m_fCost);
		}

		costs.Sort();
		float limit = costs[APPROACH_WIDTH - 1];
		array<ref GZ_TunnelApproach> kept = {};
		foreach (GZ_TunnelApproach candidate : unique)
		{
			if (candidate.m_fCost <= limit && kept.Count() < APPROACH_WIDTH)
				kept.Insert(candidate);
		}

		return kept;
	}

	//------------------------------------------------------------------------------------------------
	//! Metres of the splines the layout didn't get along
	protected void SplineMissed()
	{
		float missed = 0;
		foreach (int p, GZ_TunnelSplinePath path : m_aPaths)
		{
			if (path.m_iParent == -2)
				continue;

			float reached = -1;
			foreach (GZ_TunnelBranch b : m_aBranches)
			{
				if (b.m_iPath == p)
					reached = Math.Max(reached, b.m_fPathS);
			}

			if (reached < 0)
				missed += path.m_fLength;
			else
				missed += Math.Max(0, path.m_fLength - END_REACH - reached);
		}

		m_Layout.m_fSplineMissed = missed;
	}

	//------------------------------------------------------------------------------------------------
	//! Earth the piece needs over it: less right by an entrance, where the tunnel has only just gone in
	protected float NeedCover(GZ_TunnelBranch branch)
	{
		// switched off: anything goes (Fits takes anything under -1000 as "don't check")
		if (!m_Set.m_bCheckCover)
			return -100000;

		// From an entrance its first pieces may stick out of the ground (the mouth's surroundings get shaped by hand),
		// then have to be under it within a few pieces; from anything else, a little earth right away
		float need = Math.Min(m_Set.m_fMinCover, 0.2 + branch.m_iFromEntrance * 0.6);
		if (m_bStartIsEntrance)
			need = Math.Min(m_Set.m_fMinCover, -m_Set.m_fEntranceExposure + branch.m_iFromEntrance * 0.8);

		// Heading for a pinned entrance: right by its mouth the tunnel may be shallow too (0.2 m more earth per metre away)
		if (branch.m_iPin >= 0 && branch.m_fTargetDist >= 0)
			need = Math.Min(need, -m_Set.m_fEntranceExposure + branch.m_fTargetDist * 0.2);

		return need;
	}

	//------------------------------------------------------------------------------------------------
	//! The theme of what an open socket belongs to (the piece that has it); a pinned entrance is dug
	protected int OpenTheme(GZ_TunnelOpen open)
	{
		if (open.m_iOwner < 0 || open.m_iOwner >= m_Layout.m_aPlaced.Count())
			return GZ_TunnelTheme.DUG;

		return GZ_TunnelCatalog.ThemeOf(m_Catalog.m_aPieces[m_Layout.m_aPlaced[open.m_iOwner].m_iPiece].m_sName);
	}

	//------------------------------------------------------------------------------------------------
	//! How well a piece follows the theme of the socket it attaches to: the same theme 1, a Brk_ bridge halfway, the other
	//! theme straight on the setting (so cave pieces mostly lead on to cave pieces, dug ones to dug ones)
	protected float ThemeWeight(int fromTheme, GZ_TunnelPieceDef piece)
	{
		int to = GZ_TunnelCatalog.ThemeOf(piece.m_sName);
		if (to == fromTheme)
			return 1;

		if (to == GZ_TunnelTheme.MIX || fromTheme == GZ_TunnelTheme.MIX)
			return Math.Max(m_Set.m_fThemeSwitch, 0.5);

		return m_Set.m_fThemeSwitch;
	}

	//------------------------------------------------------------------------------------------------
	//! How heavily each corridor piece is weighted
	//! Sizes with their own cap, doorway and mask slots: S, C, P and K (not the doorframe size D)
	protected static bool PerSize(int size)
	{
		return size >= 0 && size < 5 && size != GZ_TunnelSize.D;
	}

	//------------------------------------------------------------------------------------------------
	protected float KindWeight(GZ_TunnelPieceDef piece)
	{
		// The neck (_A) and wide (_C) variants of a shape (TT_Straight_4_A, TT_Curve_10_C, ...) share the weight of their standard
		// piece: a third each of the usual one would triple the shape's share. The rock crawls (_Rock) count the same way
		float variant = 1;
		string name = piece.m_sName;

		if (IsTimbered(piece))
			return 0;

		if (name.IndexOf("Cave_Link_") == 0)
			return 0;		// cave links are placed by hand with the snap tool

		if (name.IndexOf("K_Side_") == 0)
			return 0;		// the karez side passage into the crouch tunnels: placed by hand with the snap tool

		if (name.IndexOf("K_Curve_") == 0)
			return m_Set.m_fWiggleWeight * 0.5;	// a karez meanders: its bends are its wiggle, not fine-adjustment pieces

		if (name.Length() > 3 && (name.EndsWith("_A") || name.EndsWith("_C") || name.EndsWith("_Rock")))
			variant = 0.5;

		return KindWeightBase(piece) * variant;
	}

	//------------------------------------------------------------------------------------------------
	protected float KindWeightBase(GZ_TunnelPieceDef piece)
	{
		switch (piece.m_iKind)
		{
			case GZ_TunnelKind.STRAIGHT:
			{
				// The fine-adjustment pieces (gentle curves, 1 m and 2 m straights) are for fitting things together: they
				// turn up now and then as wiggle, but must not swamp the usual straights
				if (piece.m_sName.Contains("Curve_") || piece.m_sName == "Straight_1" || piece.m_sName == "Straight_2")
					return m_Set.m_fStraightWeight * 0.1;

				float share = m_Set.m_fLongStraightShare;
				if (piece.m_sName.Contains("7.5"))
					return m_Set.m_fStraightWeight * share;

				return m_Set.m_fStraightWeight * (1 - share);
			}
			case GZ_TunnelKind.TURN: return m_Set.m_fTurnWeight * 0.5;
			case GZ_TunnelKind.BEND: return m_Set.m_fWiggleWeight * 0.5;
			case GZ_TunnelKind.HUMP: return m_Set.m_fHumpWeight;
			case GZ_TunnelKind.WATER: return m_Set.m_fWaterTrapWeight;
			case GZ_TunnelKind.SLOPE: return m_Set.m_fSlopeWeight;
			case GZ_TunnelKind.UPTURN: return m_Set.m_fUpTurnWeight * 0.5;
			case GZ_TunnelKind.UTURN: return m_Set.m_fUTurnWeight;
			case GZ_TunnelKind.LADDER: return m_Set.m_fLadderWeight;
		}

		return 0;
	}

	//------------------------------------------------------------------------------------------------
	protected bool IsLevelChange(int kind)
	{
		return kind == GZ_TunnelKind.SLOPE || kind == GZ_TunnelKind.UPTURN || kind == GZ_TunnelKind.LADDER;
	}

	//------------------------------------------------------------------------------------------------
	//! Pieces you can't see along: after one of these, the straight run starts again
	protected bool BreaksSight(int kind)
	{
		return kind == GZ_TunnelKind.TURN || kind == GZ_TunnelKind.BEND || kind == GZ_TunnelKind.UTURN || kind == GZ_TunnelKind.UPTURN || kind == GZ_TunnelKind.LADDER || kind == GZ_TunnelKind.ROOM;
	}

	//------------------------------------------------------------------------------------------------
	//! Of a piece's other sockets, the way on: facing most nearly away from the one it was entered by, nearest in height
	protected int WayOn(GZ_TunnelPieceDef piece, int entry)
	{
		GZ_TunnelSocketDef entrySocket = piece.m_aSockets[entry];
		int best = -1;
		float bestScore = 100000;
		foreach (int s, GZ_TunnelSocketDef socket : piece.m_aSockets)
		{
			if (s == entry || socket.m_iRole != GZ_TunnelRole.PATH)
				continue;

			float score = vector.Dot(socket.m_vDir, entrySocket.m_vDir) * 2 + Math.AbsFloat(socket.m_vPos[1] - entrySocket.m_vPos[1]) * 0.3;
			if (score < bestScore)
			{
				bestScore = score;
				best = s;
			}
		}

		return best;
	}

	//------------------------------------------------------------------------------------------------
	//! only: just these pieces (a spline point asked for them: the straight-run limit doesn't hold them back)
	protected bool TryCorridor(GZ_TunnelOpen open, GZ_TunnelBranch branch, array<int> only = null)
	{
		// Every corridor piece of this size, entered by each socket that fits, with its weight
		array<int> optionPiece = {};
		array<int> optionSocket = {};
		array<float> optionWeight = {};
		float depthNow = m_Api.GetTerrainSurfaceY(open.m_vPos[0], open.m_vPos[2]) - open.m_vPos[1];
		array<int> pool = m_aCorridor;
		if (only)
			pool = only;

		int fromTheme = OpenTheme(open);

		GZ_TunnelSplinePath path;
		if (branch.m_iPath >= 0)
			path = m_aPaths[branch.m_iPath];

		foreach (int index : pool)
		{
			GZ_TunnelPieceDef piece = m_Catalog.m_aPieces[index];
			if (piece.m_iSize != open.m_iSize)
				continue;

			float weight = KindWeight(piece);
			if (only)
				weight = 1;

			if (weight <= 0)
				continue;

			// (following a spline, the spline decides the height: no cap on level changes)
			if (!path && IsLevelChange(piece.m_iKind) && m_Layout.m_iLevelChanges >= m_Set.m_iMaxLevelChanges)
				continue;

			if (path && !only && branch.m_bNoTurns && IsTurn(piece.m_iKind))
				continue;

			// Seen far enough straight along already: only something that breaks the line of sight
			bool breaks = BreaksSight(piece.m_iKind);
			if (only)
				breaks = true;

			if (!breaks && m_Set.m_fMaxStraightRun > 0 && branch.m_fRun >= m_Set.m_fMaxStraightRun - 0.5)
				continue;

			foreach (int s, GZ_TunnelSocketDef socket : piece.m_aSockets)
			{
				if (socket.m_iRole != GZ_TunnelRole.PATH || socket.m_iSize != open.m_iSize)
					continue;

				// Where it would come out, and how well that keeps the depth and the heading
				vector pos;
				float yaw;
				GZ_TunnelGrower.Attach(open.m_vPos, open.m_vDir, socket, pos, yaw);
				int onIndex = WayOn(piece, s);
				float w = weight * ThemeWeight(fromTheme, piece);
				if (onIndex >= 0 && path)
				{
					GZ_TunnelSocketDef onSpline = piece.m_aSockets[onIndex];
					w *= SplineWeight(open, branch, path, pos + Rot(onSpline.m_vPos, yaw), Rot(onSpline.m_vDir, yaw), depthNow);
				}
				else if (onIndex >= 0)
				{
					GZ_TunnelSocketDef on = piece.m_aSockets[onIndex];
					vector outPos = pos + Rot(on.m_vPos, yaw);
					vector outDir = Rot(on.m_vDir, yaw);
					float depthAfter = m_Api.GetTerrainSurfaceY(outPos[0], outPos[2]) - outPos[1];
					float wantDepth = m_Set.m_fTargetCover + 1.3;
					float errorAfter = Math.AbsFloat(depthAfter - wantDepth);
					float errorNow = Math.AbsFloat(depthNow - wantDepth);
					w *= 1 / (1 + 0.6 * Math.Max(errorAfter - errorNow + 0.5, 0));
					if (branch.m_bMain && m_Set.m_fHoldBearing > 0)
					{
						float off = (YawOf(outDir) - branch.m_fBearing) * Math.DEG2RAD;
						w *= Math.Max(0.05, 1 + m_Set.m_fHoldBearing * Math.Cos(off));
					}
				}

				if (!breaks && m_Set.m_fMaxStraightRun > 0 && onIndex >= 0)
				{
					float runAfter = branch.m_fRun + vector.Distance(piece.m_aSockets[onIndex].m_vPos, socket.m_vPos);
					if (runAfter > m_Set.m_fMaxStraightRun)
						continue;
				}

				optionPiece.Insert(index);
				optionSocket.Insert(s);
				optionWeight.Insert(w);
			}
		}

		// Picked by weight, the next one if it doesn't fit, a dozen tries at most
		for (int attempt = 0; attempt < 12 && !optionPiece.IsEmpty(); attempt++)
		{
			float total = 0;
			foreach (float ow : optionWeight)
			{
				total += ow;
			}

			if (total <= 0)
				break;

			float roll = m_Rand.RandFloat01() * total;
			int chosen = optionWeight.Count() - 1;
			for (int c = 0; c < optionWeight.Count(); c++)
			{
				roll -= optionWeight[c];
				if (roll <= 0)
				{
					chosen = c;
					break;
				}
			}

			int pieceIndex = optionPiece[chosen];
			int socketIndex = optionSocket[chosen];
			optionPiece.Remove(chosen);
			optionSocket.Remove(chosen);
			optionWeight.Remove(chosen);
			if (PlaceCorridor(open, branch, pieceIndex, socketIndex))
				return true;
		}

		return false;
	}

	//------------------------------------------------------------------------------------------------
	protected bool PlaceCorridor(GZ_TunnelOpen open, GZ_TunnelBranch branch, int pieceIndex, int socketIndex)
	{
		GZ_TunnelPieceDef piece = m_Catalog.m_aPieces[pieceIndex];
		vector pos;
		float yaw;
		GZ_TunnelGrower.Attach(open.m_vPos, open.m_vDir, piece.m_aSockets[socketIndex], pos, yaw);
		GZ_TunnelPlaced placed = MakePlaced(pieceIndex, pos, yaw);
		array<int> except = {open.m_iOwner};
		if (!Fits(placed, except, NeedCover(branch)))
			return false;

		int placedIndex = Add(placed);
		if (IsLevelChange(piece.m_iKind))
			m_Layout.m_iLevelChanges++;

		JointMask(open);

		// The way on carries the branch; any other socket (the ladder's other level) starts a side branch or is closed
		int onIndex = WayOn(piece, socketIndex);
		float chord = 0;
		foreach (int s, GZ_TunnelSocketDef socket : piece.m_aSockets)
		{
			if (s == socketIndex)
				continue;

			GZ_TunnelOpen next = new GZ_TunnelOpen();
			next.m_vPos = pos + Rot(socket.m_vPos, yaw);
			next.m_vDir = Rot(socket.m_vDir, yaw);
			next.m_iSize = socket.m_iSize;
			next.m_iRole = socket.m_iRole;
			next.m_iOwner = placedIndex;
			if (s == onIndex)
			{
				next.m_iBranch = open.m_iBranch;
				chord = vector.Distance(next.m_vPos, open.m_vPos);
			}
			else
			{
				next.m_iBranch = NewBranch(false, YawOf(next.m_vDir), branch.m_iFromEntrance + 1);
				next.m_bGrow = SideGrows();
			}

			m_aOpen.Insert(next);
		}

		branch.m_fLength += chord;
		branch.m_fSinceRoom += chord;
		if (BreaksSight(piece.m_iKind))
			branch.m_fRun = 0;
		else
			branch.m_fRun += chord;

		branch.m_iFromEntrance++;
		branch.m_iPieces++;
		m_Layout.m_fLength += chord;
		if (branch.m_iPath < 0)
			m_Layout.m_fFreeLength += chord;
		return true;
	}

	//------------------------------------------------------------------------------------------------
	//! A mask over the joint at this socket, if asked for there
	protected void JointMask(GZ_TunnelOpen open)
	{
		if (open.m_iSize > GZ_TunnelSize.P)
			return;

		GZ_TunnelPieceDef owner = m_Catalog.m_aPieces[m_Layout.m_aPlaced[open.m_iOwner].m_iPiece];
		bool atDoorway = owner.m_iKind == GZ_TunnelKind.DOORWAY;
		if (m_Set.m_bMasksAtAllJoints || (atDoorway && m_Set.m_bMasksAtDoorways))
			Mask(open.m_iSize, open.m_vPos, open.m_vDir);
	}

	//------------------------------------------------------------------------------------------------
	//! A doorway onto the end of this corridor, and a room on it, by one of the room's doorframes
	//! only: one of just these rooms (a spline point asked for them)
	protected bool TryRoom(GZ_TunnelOpen open, GZ_TunnelBranch branch, array<int> only = null)
	{
		array<int> rooms = RoomChoices(m_bDeadEndRoom);
		if (only)
			rooms = only;

		if (rooms.IsEmpty())
			return false;

		// A kit whose rooms have the tunnel's own openings: the room straight onto the corridor
		int doorwayIndex = -1;
		if (PerSize(open.m_iSize))
			doorwayIndex = m_aDoorway[open.m_iSize];

		if (doorwayIndex < 0)
			return TryRoomDirect(open, branch, rooms);

		GZ_TunnelPieceDef doorway = m_Catalog.m_aPieces[doorwayIndex];
		int pathSocket = -1;
		int roomSideSocket = -1;
		foreach (int ds, GZ_TunnelSocketDef doorSocket : doorway.m_aSockets)
		{
			if (doorSocket.m_iRole == GZ_TunnelRole.PATH)
				pathSocket = ds;
			else if (doorSocket.m_iRole == GZ_TunnelRole.ROOMSIDE)
				roomSideSocket = ds;
		}

		if (pathSocket < 0 || roomSideSocket < 0)
			return false;

		vector doorPos;
		float doorYaw;
		GZ_TunnelGrower.Attach(open.m_vPos, open.m_vDir, doorway.m_aSockets[pathSocket], doorPos, doorYaw);
		GZ_TunnelPlaced doorPlaced = MakePlaced(doorwayIndex, doorPos, doorYaw);
		array<int> exceptDoor = {open.m_iOwner};
		if (!Fits(doorPlaced, exceptDoor, NeedCover(branch)))
			return false;

		vector frontPos = doorPos + Rot(doorway.m_aSockets[roomSideSocket].m_vPos, doorYaw);
		vector frontDir = Rot(doorway.m_aSockets[roomSideSocket].m_vDir, doorYaw);

		// A few rooms, each by a few of its doorframes
		for (int attempt = 0; attempt < 8; attempt++)
		{
			int roomIndex = rooms[m_Rand.RandInt(0, rooms.Count())];
			GZ_TunnelPieceDef room = m_Catalog.m_aPieces[roomIndex];
			int doorCount = room.m_aSockets.Count();
			if (doorCount == 0)
				continue;

			int entryDoor = m_Rand.RandInt(0, doorCount);
			vector roomPos;
			float roomYaw;
			GZ_TunnelGrower.Attach(frontPos, frontDir, room.m_aSockets[entryDoor], roomPos, roomYaw);
			GZ_TunnelPlaced roomPlaced = MakePlaced(roomIndex, roomPos, roomYaw);
			int doorWillBe = m_Layout.m_aPlaced.Count();
			array<int> exceptRoom = {doorWillBe, open.m_iOwner};
			if (!Fits(roomPlaced, exceptRoom, NeedCover(branch)))
				continue;

			// Both fit: build them
			int doorPlacedIndex = Add(doorPlaced);
			int roomPlacedIndex = Add(roomPlaced);
			if (m_Set.m_bMasksAtDoorways || m_Set.m_bMasksAtAllJoints)
				Mask(open.m_iSize, open.m_vPos, open.m_vDir);

			m_Layout.m_iRooms++;
			RoomDoors(roomPlacedIndex, entryDoor, open.m_iBranch, branch);
			return true;
		}

		return false;
	}

	//------------------------------------------------------------------------------------------------
	//! A room joined straight onto the corridor, by one of its openings of the corridor's size
	protected bool TryRoomDirect(GZ_TunnelOpen open, GZ_TunnelBranch branch, array<int> rooms)
	{
		int attempts = 8;
		if (m_iPendingChild >= 0)
			attempts = 24;

		for (int attempt = 0; attempt < attempts; attempt++)
		{
			int roomIndex = rooms[m_Rand.RandInt(0, rooms.Count())];
			GZ_TunnelPieceDef room = m_Catalog.m_aPieces[roomIndex];
			if (m_iPendingChild < 0 && m_Rand.RandFloat01() > ThemeWeight(OpenTheme(open), room))
				continue;

			array<int> fitting = {};
			foreach (int rs, GZ_TunnelSocketDef roomSocket : room.m_aSockets)
			{
				if (roomSocket.m_iRole == GZ_TunnelRole.PATH && roomSocket.m_iSize == open.m_iSize)
					fitting.Insert(rs);
			}

			if (fitting.IsEmpty())
				continue;

			int entryDoor = fitting[m_Rand.RandInt(0, fitting.Count())];
			vector roomPos;
			float roomYaw;
			GZ_TunnelGrower.Attach(open.m_vPos, open.m_vDir, room.m_aSockets[entryDoor], roomPos, roomYaw);
			// A junction for a branch route: one door must face the branch, another carry on
			if (m_iPendingChild >= 0 && ChildDoor(room, entryDoor, roomYaw, branch) < 0)
				continue;

			GZ_TunnelPlaced roomPlaced = MakePlaced(roomIndex, roomPos, roomYaw);
			array<int> except = {open.m_iOwner};
			if (!Fits(roomPlaced, except, NeedCover(branch)))
				continue;

			int roomPlacedIndex = Add(roomPlaced);
			JointMask(open);
			m_Layout.m_iRooms++;
			RoomDoors(roomPlacedIndex, entryDoor, open.m_iBranch, branch);
			return true;
		}

		return false;
	}

	//------------------------------------------------------------------------------------------------
	//! A junction placed for a branch route (m_iPendingChild): of the room's doors the one that faces the first stretch of
	//! that route (within 60 degrees), provided another door can carry the main way on (not facing back). -1: none
	protected int ChildDoor(GZ_TunnelPieceDef room, int entryDoor, float roomYaw, GZ_TunnelBranch branch)
	{
		if (m_iPendingChild < 0 || m_iPendingChild >= m_aPaths.Count())
			return -1;

		GZ_TunnelSplinePath child = m_aPaths[m_iPendingChild];
		vector want = child.At(Math.Min(LOOKAHEAD, child.m_fLength)) - child.First();
		want[1] = 0;
		float len = want.Length();
		if (len < 0.5)
			return -1;

		want = want * (1 / len);
		int best = -1;
		float bestCos = 0.5;
		foreach (int d, GZ_TunnelSocketDef door : room.m_aSockets)
		{
			if (d == entryDoor || door.m_iRole != GZ_TunnelRole.PATH)
				continue;

			float along = vector.Dot(Rot(door.m_vDir, roomYaw), want);
			if (along > bestCos)
			{
				bestCos = along;
				best = d;
			}
		}

		if (best < 0)
			return -1;

		bool carry = false;
		foreach (int c, GZ_TunnelSocketDef other : room.m_aSockets)
		{
			if (c == entryDoor || c == best)
				continue;

			float off = (YawOf(Rot(other.m_vDir, roomYaw)) - branch.m_fBearing) * Math.DEG2RAD;
			if (Math.Cos(off) >= -0.1)
				carry = true;
		}

		if (!carry)
			return -1;

		return best;
	}

	//------------------------------------------------------------------------------------------------
	//! A room's other doorframes: on the main way one carries on (the one most nearly along its heading), the rest are
	//! side branches now and then, and closed off otherwise
	protected void RoomDoors(int roomPlacedIndex, int entryDoor, int branchIndex, GZ_TunnelBranch branch)
	{
		GZ_TunnelPlaced placed = m_Layout.m_aPlaced[roomPlacedIndex];
		GZ_TunnelPieceDef room = m_Catalog.m_aPieces[placed.m_iPiece];
		int carryOn = -1;

		// A junction added for a branch route: its door that faces the branch leads out onto it
		int childDoor = -1;
		int childPath = m_iPendingChild;
		if (childPath >= 0 && !m_bDeadEndRoom)
			childDoor = ChildDoor(room, entryDoor, placed.m_fYaw, branch);

		if (childDoor >= 0)
			m_aPaths[childPath].m_bClaimed = true;

		if (!m_bDeadEndRoom && (branch.m_bMain || branch.m_iPath >= 0))
		{
			float bestAlong = -100;
			foreach (int d, GZ_TunnelSocketDef door : room.m_aSockets)
			{
				if (d == entryDoor || d == childDoor)
					continue;

				float off = (YawOf(Rot(door.m_vDir, placed.m_fYaw)) - branch.m_fBearing) * Math.DEG2RAD;
				float along = Math.Cos(off) + m_Rand.RandFloat01() * 0.3;
				if (along > bestAlong)
				{
					bestAlong = along;
					carryOn = d;
				}
			}
		}

		foreach (int s, GZ_TunnelSocketDef socket : room.m_aSockets)
		{
			if (s == entryDoor)
				continue;

			GZ_TunnelOpen next = new GZ_TunnelOpen();
			next.m_vPos = placed.m_vPos + Rot(socket.m_vPos, placed.m_fYaw);
			next.m_vDir = Rot(socket.m_vDir, placed.m_fYaw);
			next.m_iSize = socket.m_iSize;
			next.m_iRole = socket.m_iRole;
			next.m_iOwner = roomPlacedIndex;
			if (m_bDeadEndRoom)
			{
				// a room at a dead end: its other openings are closed off
				next.m_iBranch = branchIndex;
				next.m_bGrow = false;
			}
			else if (s == childDoor)
			{
				next.m_iBranch = NewBranch(false, YawOf(next.m_vDir), branch.m_iFromEntrance + 2);
				StartPath(m_aBranches[next.m_iBranch], childPath);
				next.m_bGrow = true;
			}
			else if (s == carryOn)
			{
				next.m_iBranch = branchIndex;
				branch.m_fSinceRoom = 0;
				branch.m_fRun = 0;
			}
			else
			{
				next.m_iBranch = NewBranch(false, YawOf(next.m_vDir), branch.m_iFromEntrance + 2);
				// A branch spline that starts by this opening goes on from it
				int child = -1;
				if (branch.m_iPath >= 0)
					child = ClaimChild(branch.m_iPath, next.m_vPos, next.m_vDir);

				if (child >= 0)
				{
					StartPath(m_aBranches[next.m_iBranch], child);
					next.m_bGrow = true;
				}
				else
				{
					next.m_bGrow = SideGrows();
				}
			}

			m_aOpen.Insert(next);
		}
	}

	//------------------------------------------------------------------------------------------------
	//! A size for a corridor leaving a room, by the weights
	protected int PickSize()
	{
		float total = m_Set.m_fStandingWeight + m_Set.m_fCrouchWeight + m_Set.m_fProneWeight;
		if (total <= 0)
			return GZ_TunnelSize.S;

		float roll = m_Rand.RandFloat01() * total;
		if (roll < m_Set.m_fStandingWeight)
			return GZ_TunnelSize.S;

		if (roll < m_Set.m_fStandingWeight + m_Set.m_fCrouchWeight)
			return GZ_TunnelSize.C;

		return GZ_TunnelSize.P;
	}

	//------------------------------------------------------------------------------------------------
	//! A room's doorframe: a doorway and a corridor on from it, or closed off
	protected void HandleDoor(GZ_TunnelOpen open)
	{
		GZ_TunnelBranch branch = m_aBranches[open.m_iBranch];
		// (on a spline the spline says how long it is)
		bool grow = open.m_bGrow && (branch.m_iPath >= 0 || GrowLength() < m_Set.m_fTargetLength);
		if (branch.m_bPathEnded)
			grow = false;

		if (grow)
		{
			int size = PickSize();
			for (int sizeTry = 0; sizeTry < 3; sizeTry++)
			{
				int doorwayIndex = m_aDoorway[size];
				if (doorwayIndex >= 0 && PlaceDoorway(open, branch, doorwayIndex))
					return;

				size = (size + 1) % 3;
			}
		}

		CloseDoor(open);
	}

	//------------------------------------------------------------------------------------------------
	protected bool PlaceDoorway(GZ_TunnelOpen open, GZ_TunnelBranch branch, int doorwayIndex)
	{
		GZ_TunnelPieceDef doorway = m_Catalog.m_aPieces[doorwayIndex];
		foreach (int s, GZ_TunnelSocketDef socket : doorway.m_aSockets)
		{
			if (socket.m_iRole != GZ_TunnelRole.ROOMSIDE)
				continue;

			vector pos;
			float yaw;
			GZ_TunnelGrower.Attach(open.m_vPos, open.m_vDir, socket, pos, yaw);
			GZ_TunnelPlaced placed = MakePlaced(doorwayIndex, pos, yaw);
			array<int> except = {open.m_iOwner};
			if (!Fits(placed, except, NeedCover(branch)))
				return false;

			int placedIndex = Add(placed);
			OpenSockets(placedIndex, s, open.m_iBranch);
			return true;
		}

		return false;
	}

	//------------------------------------------------------------------------------------------------
	protected void CloseDoor(GZ_TunnelOpen open)
	{
		if (m_iDoorCap < 0)
			return;

		GZ_TunnelPieceDef cap = m_Catalog.m_aPieces[m_iDoorCap];
		foreach (GZ_TunnelSocketDef socket : cap.m_aSockets)
		{
			if (socket.m_iRole != GZ_TunnelRole.ROOMSIDE)
				continue;

			vector pos;
			float yaw;
			GZ_TunnelGrower.Attach(open.m_vPos, open.m_vDir, socket, pos, yaw);
			Add(MakePlaced(m_iDoorCap, pos, yaw));
			return;
		}
	}

	//------------------------------------------------------------------------------------------------
	//! The rooms that may go in now: each at most once per network when so set (junctions may repeat), and no junction
	//! at a dead end
	protected array<int> RoomChoices(bool deadEnd)
	{
		array<int> choices = {};
		foreach (int r : m_aRooms)
		{
			string roomName = m_Catalog.m_aPieces[r].m_sName;
			bool junction = roomName.Contains("Junction");
			if (deadEnd && junction)
				continue;

			// a room with a single way in (a grotto) is only for the end of a branch
			if (!deadEnd && PathSockets(m_Catalog.m_aPieces[r]) < 2)
				continue;

			if (m_Set.m_bRoomsOnce && !junction && IsPlaced(r))
				continue;

			choices.Insert(r);
		}

		return choices;
	}

	//------------------------------------------------------------------------------------------------
	protected int PathSockets(GZ_TunnelPieceDef piece)
	{
		int n = 0;
		foreach (GZ_TunnelSocketDef socket : piece.m_aSockets)
		{
			if (socket.m_iRole == GZ_TunnelRole.PATH)
				n++;
		}

		return n;
	}

	//------------------------------------------------------------------------------------------------
	protected bool IsPlaced(int pieceIndex)
	{
		foreach (GZ_TunnelPlaced p : m_Layout.m_aPlaced)
		{
			if (p.m_iPiece == pieceIndex)
				return true;
		}

		return false;
	}

	//------------------------------------------------------------------------------------------------
	//! A dead end that shows why the digging stopped. Which one comes from the place, not from the random numbers, so a
	//! seed keeps growing the same network. False: none of this size fits, the plain cap goes there
	protected bool VariedEnd(GZ_TunnelOpen open)
	{
		array<int> fitting = {};
		foreach (int index : m_aVariedEnds)
		{
			if (m_Catalog.m_aPieces[index].m_iSize == open.m_iSize && !m_Catalog.m_aPieces[index].m_aSockets.IsEmpty())
				fitting.Insert(index);
		}

		if (fitting.IsEmpty())
			return false;

		int first = Math.AbsInt(Math.Round(open.m_vPos[0] * 7 + open.m_vPos[2] * 13)) % fitting.Count();
		for (int i = 0; i < fitting.Count(); i++)
		{
			int pieceIndex = fitting[(first + i) % fitting.Count()];
			vector pos;
			float yaw;
			GZ_TunnelGrower.Attach(open.m_vPos, open.m_vDir, m_Catalog.m_aPieces[pieceIndex].m_aSockets[0], pos, yaw);
			GZ_TunnelPlaced placed = MakePlaced(pieceIndex, pos, yaw);

			bool free = !HitsObstacle(placed) && !WorldHit(placed);
			foreach (int other, GZ_TunnelPlaced there : m_Layout.m_aPlaced)
			{
				if (!free)
					break;

				if (there.m_bSolid && other != open.m_iOwner && other != m_iSkipPlaced && Overlaps(placed, there))
					free = false;
			}

			if (!free)
				continue;

			Add(placed);
			JointMask(open);
			return true;
		}

		return false;
	}

	//------------------------------------------------------------------------------------------------
	//! The end of a corridor: a way out to the surface if one's wanted and the ground fits, otherwise a dead end
	protected void EndHere(GZ_TunnelOpen open, bool forced)
	{
		// (following splines, entrances only where a point asks for one)
		if (FreeEnd(open) && m_Layout.m_iEntrances < m_Set.m_iExtraEntrances && TryEntrance(open))
			return;

		// A corridor that just stops makes more sense ending in a room: one that hasn't been used yet, if it fits
		// (not after a room's own openings, so this doesn't chain)
		if (FreeEnd(open) && m_Set.m_bRoomAtDeadEnds && m_Layout.m_iRooms < m_Set.m_iMaxRooms && open.m_iBranch >= 0 &&
			open.m_iOwner >= 0 && m_Catalog.m_aPieces[m_Layout.m_aPlaced[open.m_iOwner].m_iPiece].m_iKind != GZ_TunnelKind.ROOM)
		{
			m_bDeadEndRoom = true;
			bool roomed = TryRoom(open, m_aBranches[open.m_iBranch]);
			m_bDeadEndRoom = false;
			if (roomed)
				return;
		}

		m_Layout.m_iCaps++;
		if (forced)
			m_Layout.m_iForcedCaps++;

		if (m_Set.m_bVariedEnds && VariedEnd(open))
			return;

		// Standing: the blocked path. Crouching and prone: their doorway, closed off
		int capIndex = -1;
		if (PerSize(open.m_iSize))
			capIndex = m_aCap[open.m_iSize];

		if (capIndex >= 0)
		{
			GZ_TunnelPieceDef cap = m_Catalog.m_aPieces[capIndex];
			vector pos;
			float yaw;
			GZ_TunnelGrower.Attach(open.m_vPos, open.m_vDir, cap.m_aSockets[0], pos, yaw);
			Add(MakePlaced(capIndex, pos, yaw));
			JointMask(open);
			return;
		}

		// Crouching and prone have no blocked path: the blocked doorway, where that size's doorway would go
		int doorwayIndex = -1;
		if (PerSize(open.m_iSize))
			doorwayIndex = m_aDoorway[open.m_iSize];

		if (doorwayIndex < 0 || m_iDoorCap < 0)
		{
			Mask(open.m_iSize, open.m_vPos, open.m_vDir);
			return;
		}

		GZ_TunnelPieceDef doorway = m_Catalog.m_aPieces[doorwayIndex];
		foreach (GZ_TunnelSocketDef socket : doorway.m_aSockets)
		{
			if (socket.m_iRole != GZ_TunnelRole.PATH)
				continue;

			vector doorPos;
			float doorYaw;
			GZ_TunnelGrower.Attach(open.m_vPos, open.m_vDir, socket, doorPos, doorYaw);
			Add(MakePlaced(m_iDoorCap, doorPos, doorYaw));
			Mask(open.m_iSize, open.m_vPos, open.m_vDir);
			return;
		}
	}

	//------------------------------------------------------------------------------------------------
	//! An entrance piece on the end of a corridor, if its top comes out near enough the ground and it's far enough
	//! from the other ways in
	//! only: one of just these (a spline point asked for an entry there: the spacing between entrances doesn't apply)
	protected bool TryEntrance(GZ_TunnelOpen open, array<int> only = null)
	{
		array<int> pieces = m_aEntrancePieces;
		if (only)
			pieces = only;

		foreach (vector other : m_aEntrances)
		{
			if (!only && vector.DistanceXZ(other, open.m_vPos) < m_Set.m_fEntranceSpacing)
				return false;
		}

		foreach (int index : pieces)
		{
			GZ_TunnelPieceDef piece = m_Catalog.m_aPieces[index];
			if (piece.m_iSize != open.m_iSize || piece.m_aSockets.IsEmpty())
				continue;

			vector pos;
			float yaw;
			GZ_TunnelGrower.Attach(open.m_vPos, open.m_vDir, piece.m_aSockets[0], pos, yaw);
			float top = pos[1] + piece.m_vMax[1];
			float ground = m_Api.GetTerrainSurfaceY(pos[0], pos[2]);
			if (Math.AbsFloat(ground - top) > m_Set.m_fEntranceTolerance)
				continue;

			GZ_TunnelPlaced placed = MakePlaced(index, pos, yaw);
			array<int> except = {open.m_iOwner};
			if (!Fits(placed, except, -100000))
				continue;

			Add(placed);
			JointMask(open);
			m_Layout.m_iEntrances++;
			m_aEntrances.Insert(pos);
			m_Layout.m_aEntrancePoints.Insert(Vector(pos[0], ground, pos[2]));
			return true;
		}

		return false;
	}

	//------------------------------------------------------------------------------------------------
	//! Lower is better
	protected void Score()
	{
		// Following splines: how much of them it got along, and what their points asked for
		if (m_bSplineMode)
		{
			float splineCost = m_Layout.m_fSplineMissed * 2;
			splineCost += m_Layout.m_iMarksFailed * 10;
			splineCost += m_Layout.m_iForcedCaps * 4;
			splineCost += m_Layout.m_iOpenLeft * 20;

			// Connect mode: every entrance left unconnected outweighs everything else; of the layouts that connect all,
			// the one that moves the entrances least
			splineCost += (m_Layout.m_iPinned - m_Layout.m_iDocked) * 1000;
			if (!m_aPins.IsEmpty())
			{
				// the maze round the routes: near the wanted length, with the wanted rooms and ways out
				splineCost += Math.AbsFloat(m_Set.m_fTargetLength - m_Layout.m_fFreeLength) / Math.Max(m_Set.m_fTargetLength, 1) * 30;
				splineCost += (m_Set.m_iMaxRooms - m_Layout.m_iRooms) * 3;
				splineCost += (m_Set.m_iExtraEntrances - m_Layout.m_iEntrances) * 5;
			}

			foreach (GZ_TunnelDocking docking : m_Layout.m_aDockings)
			{
				if (docking.m_bDocked)
					splineCost += NudgeOf(docking.m_fMove, docking.m_fTurn, docking.m_fRise) * 3;
			}

			m_Layout.m_fCost = splineCost;
			return;
		}

		float cost = 0;
		cost += Math.AbsFloat(m_Set.m_fTargetLength - m_Layout.m_fLength) / Math.Max(m_Set.m_fTargetLength, 1) * 100;
		cost += (m_Set.m_iMaxRooms - m_Layout.m_iRooms) * 10;
		cost += (m_Set.m_iExtraEntrances - m_Layout.m_iEntrances) * 15;
		cost += m_Layout.m_iForcedCaps * 4;
		cost += m_Layout.m_iOpenLeft * 20;
		m_Layout.m_fCost = cost;
	}
}
#endif
