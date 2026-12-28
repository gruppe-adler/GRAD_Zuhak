#ifdef WORKBENCH
//! One-time job (2026-12-28): puts the concrete canal in place of the kerbs of the north canal, see Docs/blender/concrete_canal/README.md.
//! - takes the two kerb generators with their 582 kerbs away, and the loose kerb at the weir; the two kerb lines stay, empty
//! - water 0.5 m wide along canal_north, 0.5 / 0.9 / 1.15 / 1.15 m at the last four points of canal_north_middle
//! - point 9 of canal_north onto the axis of the concrete pipe
//! - lowers eleven height points of the ground, by 20 cm at most
//! - puts a concrete canal generator under each of the two lines and lets it place its pieces
//! Checks first that everything is there and as expected, otherwise it changes nothing. Undo: twice, the ground is a step of its own.
[WorkbenchPluginAttribute(name: "North canal: kerbs to concrete canal", description: "One-time job: replaces the kerbs of the north canal with the concrete canal.", wbModules: {"WorldEditor"}, awesomeFontCode: 0xF773)]
class GZ_NorthCanalPlugin : WorldEditorPlugin
{
	protected static const string NORTH = "canal_north";
	protected static const string MIDDLE = "canal_north_middle";
	protected static const ref array<string> KERB_LINES = { "canal_north_kerb_start_n", "canal_north_kerb_start_s" };
	protected static const string KERB_GENERATOR = "WG_ConcreteKerb_01.et";
	protected static const string KERB = "ConcreteKerb_01_2m_v2.et";
	protected static const vector LOOSE_KERB = "613.291 0 844.189";
	protected static const ResourceName GENERATOR = "{6E3832A6DE2780E4}Prefabs/WEGenerators/Water/GZ_ConcreteCanalGenerator.et";
	protected static const ResourceName ADAPTER = "{5A6092DEDDA554A7}Prefabs/Structures/Irrigation/ConcreteCanal/GZ_ConcreteCanal_WeirAdapter.et";
	protected static const ResourceName CHUTE = "{98316E5AD5A8BD15}Prefabs/Structures/Irrigation/ConcreteCanal/GZ_ConcreteCanal_Chute.et";
	protected static const vector PIPE_POINT = "1183.30 0 1054.65";
	protected static const ref array<float> END_WIDTHS = { 0.5, 0.9, 1.15, 1.15 };

	// x, height before, z; and the wanted height (Docs/blender/concrete_canal/cc_sculpt.py)
	protected static const ref array<vector> GROUND = {
		"611 -31.083 842", "611 -31.045 843", "614 -31.015 845", "624 -31.015 853", "624 -31.030 854", "666 -31.023 866",
		"1177 -31.053 1048", "1177 -31.053 1049", "1178 -31.755 1049", "1251 -33.002 1091", "1251 -31.882 1092"
	};
	protected static const ref array<float> WANTED = { -31.110, -31.073, -31.034, -31.051, -31.047, -31.038, -31.065, -31.253, -31.816, -33.038, -31.941 };
	protected static const float GROUND_CHANGED = 0.05;		//!< [m] more than this off the height it was worked out for: leave that point alone

	//------------------------------------------------------------------------------------------------
	override void Run()
	{
		WorldEditor editor = Workbench.GetModule(WorldEditor);
		if (!editor)
			return;

		WorldEditorAPI api = editor.GetApi();
		if (!api || !api.GetWorld())
			return;

		IEntitySource north;
		IEntitySource middle;
		IEntitySource looseKerb;
		array<IEntitySource> kerbGenerators = {};
		int count = api.GetEditorEntityCount();
		for (int i = 0; i < count; i++)
		{
			IEntitySource src = api.GetEditorEntity(i);
			if (!src)
				continue;

			string name = src.GetName();
			if (name == NORTH)
				north = src;
			else if (name == MIDDLE)
				middle = src;
			else if (KERB_LINES.Contains(name))
				FindKerbGenerators(src, kerbGenerators);
			else if (!src.GetParent() && IsPrefab(src, KERB))
			{
				IEntity kerb = api.SourceToEntity(src);
				if (kerb && vector.DistanceXZ(kerb.GetOrigin(), LOOSE_KERB) < 0.5)
					looseKerb = src;
			}
		}

		if (!north || !middle)
		{
			Stop("the lines canal_north and canal_north_middle are not both in this world");
			return;
		}

		if (HasCanal(north) || HasCanal(middle))
		{
			Stop("there is a concrete canal generator already");
			return;
		}

		int pipePoint = NearestPoint(api, north, PIPE_POINT);
		if (pipePoint < 0)
		{
			Stop("canal_north has no point within 1.5 m of the concrete pipe, the line was changed since the pieces were made");
			return;
		}

		BaseContainerList middlePoints = middle.GetObjectArray("Points");
		if (!middlePoints || middlePoints.Count() < 10)
		{
			Stop("canal_north_middle has too few points");
			return;
		}

		int lowered = LowerGround(api, editor);

		api.BeginEntityAction("North canal: concrete canal for the kerbs");

		int kerbs = 0;
		foreach (IEntitySource generator : kerbGenerators)
		{
			array<IEntitySource> children = {};
			for (int c = 0, childCount = generator.GetNumChildren(); c < childCount; c++)
			{
				children.Insert(generator.GetChild(c).ToEntitySource());
			}

			kerbs += children.Count();
			if (!children.IsEmpty())
				api.DeleteEntities(children);

			api.DeleteEntity(generator);
		}

		if (looseKerb)
			api.DeleteEntity(looseKerb);

		// widths and the point before the generators, which read the line
		BaseContainerList northPoints = north.GetObjectArray("Points");
		for (int p = 0, pointCount = northPoints.Count(); p < pointCount; p++)
		{
			if (WidthEntry(northPoints.Get(p)) >= 0)
				SetWidth(api, north, p, 0.5);
		}

		int first = middlePoints.Count() - END_WIDTHS.Count();
		foreach (int w, float width : END_WIDTHS)
		{
			SetWidth(api, middle, first + w, width);
		}

		MovePoint(api, north, pipePoint);

		IEntitySource middleCanal = CreateCanal(api, middle, 3, 0);
		if (middleCanal)
			AddStretch(api, middleCanal, 0, -4.473, 0, ADAPTER, true, false);

		IEntitySource northCanal = CreateCanal(api, north, 0, 8.32);
		if (northCanal)
		{
			AddStretch(api, northCanal, 0, 42.0, 45.7, ResourceName.Empty, false, false);			// pipes under the stairs
			AddStretch(api, northCanal, 1, -52.50, -48.509, ResourceName.Empty, false, false);		// the concrete pipe
			AddStretch(api, northCanal, 2, -48.509, -42.918, CHUTE, false, true);
		}

		// last: this is what lets them place their pieces
		if (middleCanal)
			api.SetVariableValue(middleCanal, null, "m_bPreviewOnly", "0");

		if (northCanal)
			api.SetVariableValue(northCanal, null, "m_bPreviewOnly", "0");

		api.EndEntityAction();

		int middlePieces = Pieces(middleCanal);
		int northPieces = Pieces(northCanal);
		PrintFormat("GZ north canal: %1 kerb generators with %2 kerbs taken away, loose kerb %3, %4 ground points lowered, pieces placed: %5 on canal_north_middle, %6 on canal_north", kerbGenerators.Count(), kerbs, looseKerb != null, lowered, middlePieces, northPieces, level: LogLevel.NORMAL);
	}

	//------------------------------------------------------------------------------------------------
	protected void Stop(string why)
	{
		Print("GZ north canal: nothing changed, " + why, LogLevel.WARNING);
	}

	//------------------------------------------------------------------------------------------------
	protected bool IsPrefab(IEntitySource src, string file)
	{
		BaseContainer container = src;
		while (container)
		{
			string path = container.GetResourceName();
			if (path.EndsWith("/" + file))
				return true;

			container = container.GetAncestor();
		}

		return false;
	}

	//------------------------------------------------------------------------------------------------
	protected void FindKerbGenerators(IEntitySource line, notnull array<IEntitySource> found)
	{
		for (int c = 0, count = line.GetNumChildren(); c < count; c++)
		{
			IEntitySource child = line.GetChild(c).ToEntitySource();
			if (child && IsPrefab(child, KERB_GENERATOR))
				found.Insert(child);
		}
	}

	//------------------------------------------------------------------------------------------------
	protected bool HasCanal(IEntitySource line)
	{
		for (int c = 0, count = line.GetNumChildren(); c < count; c++)
		{
			IEntitySource child = line.GetChild(c).ToEntitySource();
			if (child && child.GetClassName() == "GZ_ConcreteCanalGeneratorEntity")
				return true;
		}

		return false;
	}

	//------------------------------------------------------------------------------------------------
	protected int Pieces(IEntitySource generator)
	{
		if (!generator)
			return 0;

		return generator.GetNumChildren();
	}

	//------------------------------------------------------------------------------------------------
	protected int NearestPoint(WorldEditorAPI api, IEntitySource line, vector place)
	{
		IEntity entity = api.SourceToEntity(line);
		BaseContainerList points = line.GetObjectArray("Points");
		if (!entity || !points)
			return -1;

		int best = -1;
		float bestDistance = 1.5;
		for (int p = 0, count = points.Count(); p < count; p++)
		{
			vector local;
			points.Get(p).Get("Position", local);
			float distance = vector.DistanceXZ(entity.CoordToParent(local), place);
			if (distance < bestDistance)
			{
				bestDistance = distance;
				best = p;
			}
		}

		return best;
	}

	//------------------------------------------------------------------------------------------------
	//! Its height stays
	protected void MovePoint(WorldEditorAPI api, IEntitySource line, int point)
	{
		vector before;
		line.GetObjectArray("Points").Get(point).Get("Position", before);
		vector local = api.SourceToEntity(line).CoordToLocal(PIPE_POINT);
		api.SetVariableValue(line, { new ContainerIdPathEntry("Points", point) }, "Position", string.Format("%1 %2 %3", local[0], before[1], local[2]));
	}

	//------------------------------------------------------------------------------------------------
	//! Index of the point's river data, -1 = it has none
	protected int WidthEntry(BaseContainer point)
	{
		BaseContainerList data = point.GetObjectArray("Data");
		if (!data)
			return -1;

		for (int d = 0, count = data.Count(); d < count; d++)
		{
			if (data.Get(d).GetClassName() == "RiverPointData")
				return d;
		}

		return -1;
	}

	//------------------------------------------------------------------------------------------------
	protected void SetWidth(WorldEditorAPI api, IEntitySource line, int point, float width)
	{
		array<ref ContainerIdPathEntry> path = { new ContainerIdPathEntry("Points", point) };
		int entry = WidthEntry(line.GetObjectArray("Points").Get(point));
		if (entry < 0)
		{
			entry = 0;
			api.CreateObjectArrayVariableMember(line, path, "Data", "RiverPointData", 0);
		}

		path.Insert(new ContainerIdPathEntry("Data", entry));
		if (!api.SetVariableValue(line, path, "WidthOverride", "Fixed") || !api.SetVariableValue(line, path, "FixedWidth", width.ToString()))
			PrintFormat("GZ north canal: the width at point %1 of %2 could not be set to %3", point, line.GetName(), width, level: LogLevel.WARNING);
	}

	//------------------------------------------------------------------------------------------------
	protected IEntitySource CreateCanal(WorldEditorAPI api, IEntitySource line, float foundation, float turnAfterEnd)
	{
		IEntitySource created = api.CreateEntity(GENERATOR, string.Empty, line.GetLayerID(), line, vector.Zero, vector.Zero);
		if (!created)
		{
			Print("GZ north canal: could not create the generator under " + line.GetName(), LogLevel.WARNING);
			return null;
		}

		api.SetVariableValue(created, null, "m_fFoundation", foundation.ToString());
		api.SetVariableValue(created, null, "m_fTurnAfterEnd", turnAfterEnd.ToString());
		return created;
	}

	//------------------------------------------------------------------------------------------------
	protected void AddStretch(WorldEditorAPI api, IEntitySource generator, int index, float from, float to, ResourceName prefab, bool coversStart, bool coversEnd)
	{
		api.CreateObjectArrayVariableMember(generator, null, "m_aOwnStretches", "GZ_ConcreteCanalOwnStretch", index);
		array<ref ContainerIdPathEntry> path = { new ContainerIdPathEntry("m_aOwnStretches", index) };
		// the end first: a stretch from below 0 to 0 is whole at every step
		bool ok = api.SetVariableValue(generator, path, "m_fTo", to.ToString());
		ok = api.SetVariableValue(generator, path, "m_fFrom", from.ToString()) && ok;
		if (!prefab.IsEmpty())
			ok = api.SetVariableValue(generator, path, "m_sPrefab", prefab) && ok;

		if (coversStart)
			ok = api.SetVariableValue(generator, path, "m_bCoversStart", "1") && ok;

		if (coversEnd)
			ok = api.SetVariableValue(generator, path, "m_bCoversEnd", "1") && ok;

		if (!ok)
			PrintFormat("GZ north canal: stretch %1 (%2 to %3 m) is not complete", index, from, to, level: LogLevel.WARNING);
	}

	//------------------------------------------------------------------------------------------------
	//! Only lowers, and only points that still are as high as when it was worked out. The way of reading the tiles is that of GZ_RiverBed.c
	protected int LowerGround(WorldEditorAPI api, WorldEditor editor)
	{
		float unit = api.GetTerrainUnitScale();
		int tilesX = api.GetTerrainTilesX();
		int tilesZ = api.GetTerrainTilesY();
		vector boundsMin;
		vector boundsMax;
		if (unit <= 0 || tilesX < 1 || tilesZ < 1 || !editor.GetTerrainBounds(boundsMin, boundsMax))
			return 0;

		int sizeX = api.GetTerrainResolutionX() / tilesX;
		int sizeZ = api.GetTerrainResolutionY() / tilesZ;
		if (!api.BeginTerrainAction("North canal: ground"))
			Print("GZ north canal: the editor did not open a terrain action", LogLevel.WARNING);

		map<int, ref array<float>> tiles = new map<int, ref array<float>>();
		int lowered = 0;
		foreach (int i, vector place : GROUND)
		{
			int column = Math.Round((place[0] - boundsMin[0]) / unit);
			int row = Math.Round((place[2] - boundsMin[2]) / unit);
			int tileX = column / sizeX;
			int tileZ = row / sizeZ;
			int tile = tileZ * tilesX + tileX;
			array<float> heights = tiles.Get(tile);
			if (!heights)
			{
				heights = {};
				bool read = api.GetTerrainSurfaceTile(0, tileX, tileZ, heights);
				if (!read || heights.Count() != sizeX * sizeZ)
				{
					PrintFormat("GZ north canal: terrain tile %1 %2 could not be read (answer %3, %4 heights, expected %5 x %6)", tileX, tileZ, read, heights.Count(), sizeX, sizeZ, level: LogLevel.WARNING);
					continue;
				}

				tiles.Set(tile, heights);
			}

			int index = (row - tileZ * sizeZ) * sizeX + column - tileX * sizeX;
			float now = heights[index];
			float real = api.GetTerrainSurfaceY(place[0], place[2]);
			if (Math.AbsFloat(now - place[1]) > GROUND_CHANGED || Math.AbsFloat(now - real) > 0.03)
			{
				PrintFormat("GZ north canal: ground at %1 %2 is %3 (seen %4), expected %5: left as it is", place[0], place[2], now, real, place[1], level: LogLevel.WARNING);
				continue;
			}

			if (WANTED[i] >= now)
				continue;

			PrintFormat("GZ north canal: ground at %1 %2 from %3 to %4", place[0], place[2], now, WANTED[i], level: LogLevel.NORMAL);
			heights[index] = WANTED[i];
			lowered++;
		}

		foreach (int number, array<float> changed : tiles)
		{
			if (lowered > 0 && !api.SetTerrainSurfaceTile(0, number % tilesX, number / tilesX, changed))
				PrintFormat("GZ north canal: terrain tile %1 could not be written", number, level: LogLevel.WARNING);
		}

		api.EndTerrainAction("North canal: ground");
		return lowered;
	}
}
#endif
