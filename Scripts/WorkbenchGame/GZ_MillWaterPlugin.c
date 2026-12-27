#ifdef WORKBENCH
//! Lays real river water through the water mill (Prefabs/Structures/Irrigation/River/GZ_WaterMill_01.et) and its flumes (GZ_MillFlume_4m.et).
//!
//! Select the mill and the flumes that lead to it, then Plugins > Water Mill: lay water. One undo step.
//! - GZ_MillWater_Feed_...: one river along all selected flumes and down the hollow trunk to the wheel, as wide as the wood is
//!   at each point. A run with the same mill lays it anew, so run it again after moving mill or flumes.
//! - GZ_MillWater_Outlet_...: the river that leaves under the mill. Laid only if there is none yet: its far end is yours to
//!   drag on to the river, and a second run leaves it alone.
//! The ground is not changed.
[WorkbenchPluginAttribute(name: "Water Mill: lay water", description: "Select the water mill and its flumes: lays a river along the flumes and down the trunk to the wheel, and one that leaves under the mill.", wbModules: {"WorldEditor"}, awesomeFontCode: 0xF773)]
class GZ_MillWaterPlugin : WorldEditorPlugin
{
	protected static const string NAME_FEED = "GZ_MillWater_Feed_";
	protected static const string NAME_OUTLET = "GZ_MillWater_Outlet_";
	protected static const string MILL = "GZ_WaterMill_01";
	protected static const string FLUME = "GZ_MillFlume_4m";
	protected static const ResourceName RIVER = "{DBFC6B2C12D5ED5A}PrefabLibrary/DefaultLibrary/Generators/Water/River/R_RiverMedium_01.et";
	protected static const ResourceName MATERIAL = "{07EB465BC4A300DC}Terrains/Common/Water/River/bamiyan_river_weir.emat";	// the large west weir's
	protected static const float NEAR_FEED = 10;		//!< [m] a feed laid earlier that ends this close to the wheel is this mill's, also when the mill was moved a little
	protected static const float NEAR_OUTLET = 3;		//!< [m] the same for the start of the outlet
	protected static const float STEP_WARN = 0.25;		//!< [m] flumes further apart than this in height or place are reported

	// Water surface in the pieces' own space: x, y (up), z, and the width there. Printed by Docs/blender/river_pieces/mill_build.py
	// and rp_build.py: change them together with the models
	protected static const ref array<vector> TRUNK = {
		"1.8 2.835 -6.259", "1.813 2.525 -5.836", "1.824 2.234 -5.398", "1.833 1.927 -4.972",
		"1.843 1.279 -4.147", "1.836 0.487 -3.102", "1.814 -0.286 -2.041", "1.794 -1.046 -0.971"
	};
	protected static const ref array<float> TRUNK_WIDTH = { 0.467, 0.432, 0.376, 0.338, 0.308, 0.272, 0.235, 0.198 };
	protected static const ref array<vector> TROUGH = { "0 0.04 -4.16", "0.009 0.037 -3.827", "0.016 0.034 -3.494", "0.013 0.02 -2.08", "-0.021 0 0" };
	protected static const ref array<float> TROUGH_WIDTH = { 0.501, 0.404, 0.299, 0.3, 0.326 };
	protected static const ref array<vector> OUTLET = { "1.8 -1.33 -1.5", "1.8 -1.33 0.5", "1.8 -1.34 2.75", "1.8 -1.4 5" };
	protected static const float OUTLET_WIDTH = 1.5;

	//------------------------------------------------------------------------------------------------
	override void Run()
	{
		WorldEditor worldEditor = Workbench.GetModule(WorldEditor);
		if (!worldEditor)
			return;

		WorldEditorAPI api = worldEditor.GetApi();
		if (!api || !api.GetWorld())
			return;

		IEntity mill;
		array<IEntity> flumes = {};
		for (int i = api.GetSelectedEntitiesCount() - 1; i >= 0; i--)
		{
			IEntitySource src = api.GetSelectedEntity(i);
			if (!src)
				continue;

			IEntity entity = api.SourceToEntity(src);
			if (!entity)
				continue;

			if (IsPiece(src, MILL))
				mill = entity;
			else if (IsPiece(src, FLUME))
				flumes.Insert(entity);
		}

		if (!mill)
		{
			Workbench.Dialog("Water Mill", "Select the water mill and the flumes that lead to it, then run this again.");
			return;
		}

		array<vector> line = {};
		array<float> widths = {};
		string notes = Feed(mill, flumes, line, widths);

		int layer = api.EntityToSource(mill).GetLayerID();
		array<vector> outlet = {};
		array<float> outletWidths = {};
		Append(mill, OUTLET, null, outlet, outletWidths);

		// looked up before anything changes: deleting renumbers the editor's entities
		vector foot = line[line.Count() - 1];
		array<IEntitySource> old = {};
		bool hasOutlet = false;
		int count = api.GetEditorEntityCount();
		for (int i = 0; i < count; i++)
		{
			IEntitySource src = api.GetEditorEntity(i);
			if (!src)
				continue;

			string name = src.GetName();
			if (name.StartsWith(NAME_FEED) && PointDistance(api, src, true, foot) < NEAR_FEED)
				old.Insert(src);
			else if (name.StartsWith(NAME_OUTLET) && PointDistance(api, src, false, outlet[0]) < NEAR_OUTLET)
				hasOutlet = true;
		}

		api.BeginEntityAction("Water mill: lay water");
		foreach (IEntitySource shape : old)
		{
			for (int c = shape.GetNumChildren() - 1; c >= 0; c--)
			{
				api.DeleteEntity(shape.GetChild(c).ToEntitySource());
			}

			api.DeleteEntity(shape);
		}

		bool ok = Lay(api, NAME_FEED, line, widths, layer);
		if (!hasOutlet)
			ok = Lay(api, NAME_OUTLET, outlet, outletWidths, layer) && ok;

		api.EndEntityAction();

		string what = string.Format("Feed laid over %1 flume(s), %2 m of water, surface at the intake %3.", flumes.Count(), Length(line).ToString(-1, 1), line[0][1].ToString(-1, 2));
		if (hasOutlet)
			what += " The outlet's river was there already and is unchanged.";
		else
			what += " Outlet laid: drag its last point to the river.";

		if (!ok)
			what += "\nSomething could not be created, see the log console.";

		Print("GZ_MillWater: " + what + notes);
		Workbench.Dialog("Water Mill", what + notes);
	}

	//------------------------------------------------------------------------------------------------
	//! The piece's prefab, or a prefab or world entity made from it
	protected bool IsPiece(IEntitySource src, string piece)
	{
		BaseContainer container = src;
		while (container)
		{
			string path = container.GetResourceName();
			if (path.EndsWith("/" + piece + ".et"))
				return true;

			container = container.GetAncestor();
		}

		return false;
	}

	//------------------------------------------------------------------------------------------------
	//! The water of the flumes, the one furthest from the mill first, and of the trunk. Returns what does not fit together
	protected string Feed(notnull IEntity mill, notnull array<IEntity> flumes, notnull array<vector> line, notnull array<float> widths)
	{
		string notes;
		vector next = mill.CoordToParent(TRUNK[0]);
		array<IEntity> chain = {};
		array<IEntity> left = {};
		left.Copy(flumes);

		// from the mill upwards: whichever flume ends nearest to where the last one begins
		while (!left.IsEmpty())
		{
			int best = 0;
			float bestDistance = 1000000;
			foreach (int i, IEntity flume : left)
			{
				float distance = vector.Distance(flume.CoordToParent(TROUGH[TROUGH.Count() - 1]), next);
				if (distance < bestDistance)
				{
					bestDistance = distance;
					best = i;
				}
			}

			IEntity nearest = left[best];
			vector end = nearest.CoordToParent(TROUGH[TROUGH.Count() - 1]);
			if (end[1] < next[1] - 0.01)
				notes += string.Format("\nThe flume at %1 ends %2 m too low: the water would have to climb.", nearest.GetOrigin(), (next[1] - end[1]).ToString(-1, 2));
			else if (end[1] > next[1] + STEP_WARN || vector.DistanceXZ(end, next) > STEP_WARN * 2)
				notes += string.Format("\nThe flume at %1 does not meet the next piece (%2 m apart).", nearest.GetOrigin(), bestDistance.ToString(-1, 2));

			chain.InsertAt(nearest, 0);
			left.RemoveOrdered(best);
			next = nearest.CoordToParent(TROUGH[0]);
		}

		foreach (IEntity flume : chain)
		{
			Append(flume, TROUGH, TROUGH_WIDTH, line, widths);
		}

		Append(mill, TRUNK, TRUNK_WIDTH, line, widths);
		return notes;
	}

	//------------------------------------------------------------------------------------------------
	//! Adds a piece's water in world space. A flume reaches a little into the
	//! next one: points that would run back are left out
	protected void Append(notnull IEntity piece, notnull array<vector> local, array<float> localWidths, notnull array<vector> line, notnull array<float> widths)
	{
		foreach (int i, vector point : local)
		{
			vector world = piece.CoordToParent(point);
			float width = OUTLET_WIDTH;
			if (localWidths)
				width = localWidths[i];

			int last = line.Count() - 1;
			if (last > 0)
			{
				vector run = line[last] - line[last - 1];
				if (vector.Dot(world - line[last], run) <= 0 || vector.Distance(world, line[last]) < 0.15)
					continue;
			}

			line.Insert(world);
			widths.Insert(width);
		}
	}

	//------------------------------------------------------------------------------------------------
	//! Metres from a line's first or last point to a place
	protected float PointDistance(WorldEditorAPI api, IEntitySource shape, bool last, vector at)
	{
		IEntity entity = api.SourceToEntity(shape);
		BaseContainerList points = shape.GetObjectArray("Points");
		if (!entity || !points || points.Count() == 0)
			return 1000000;

		int index = 0;
		if (last)
			index = points.Count() - 1;

		vector local;
		points.Get(index).Get("Position", local);
		return vector.Distance(entity.CoordToParent(local), at);
	}

	//------------------------------------------------------------------------------------------------
	protected float Length(notnull array<vector> line)
	{
		float length = 0;
		for (int i = line.Count() - 1; i > 0; i--)
		{
			length += vector.Distance(line[i], line[i - 1]);
		}

		return length;
	}

	//------------------------------------------------------------------------------------------------
	//! A river along the points (world), with its own width at every point
	protected bool Lay(WorldEditorAPI api, string prefix, notnull array<vector> line, notnull array<float> widths, int layer)
	{
		vector origin = line[0];
		string name = string.Format("%1%2_%3", prefix, System.GetTickCount(), Math.RandomInt(0, 1000000));
		IEntitySource shape = api.CreateEntity("PolylineShapeEntity", name, layer, null, origin, vector.Zero);
		if (!shape)
		{
			Print("GZ_MillWater: could not create the water's line", LogLevel.WARNING);
			return false;
		}

		float widest = 0;
		foreach (int i, vector point : line)
		{
			vector local = point - origin;
			widest = Math.Max(widest, widths[i]);
			array<ref ContainerIdPathEntry> path = { new ContainerIdPathEntry("Points", i) };
			api.CreateObjectArrayVariableMember(shape, null, "Points", "ShapePoint", i);
			api.SetVariableValue(shape, path, "Position", string.Format("%1 %2 %3", local[0], local[1], local[2]));
			if (!api.CreateObjectArrayVariableMember(shape, path, "Data", "RiverPointData", 0))
			{
				Print("GZ_MillWater: could not set the width at point " + i, LogLevel.WARNING);
				continue;
			}

			path.Insert(new ContainerIdPathEntry("Data", 0));
			if (!api.SetVariableValue(shape, path, "WidthOverride", "Fixed") || !api.SetVariableValue(shape, path, "FixedWidth", widths[i].ToString()))
				Print("GZ_MillWater: could not set the width at point " + i, LogLevel.WARNING);
		}

		IEntitySource river = api.CreateEntity(RIVER, string.Empty, layer, shape, vector.Zero, vector.Zero);
		if (!river)
		{
			Print("GZ_MillWater: could not create the river - " + RIVER, LogLevel.WARNING);
			return false;
		}

		api.SetVariableValue(river, null, "Width", widest.ToString());
		api.SetVariableValue(river, null, "SplineOffsetUp", "0");	// the prefab draws the water 0.139 m above its line
		api.SetVariableValue(river, null, "Material", MATERIAL);
		api.SetVariableValue(river, null, "ReverseFlow", "1");	// flows from the first point to the last

		string guid = "7";
		for (int d = 0; d < 15; d++)
		{
			guid += string.Format("%1", Math.RandomInt(0, 10));
		}

		api.SetVariableValue(river, null, "GUID", guid);
		return true;
	}
}
#endif
