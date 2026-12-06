[EntityEditorProps(category: "GameScripted/Generators", description: "Vanilla prefab generator (bushlines, treelines) that keeps clear of roads, rivers, power lines, tracks, lakes and objects (see Prefabs/Generators/Bushline/GZ_PG_*)", dynamicBox: true, visible: false)]
class GZ_PrefabGeneratorEntityClass : PrefabGeneratorEntityClass
{
}

//! The vanilla PrefabGeneratorEntity with the obstacle check it lacks (its source carries "TODO: make it use SCR_ObstacleDetector?").
//! After the vanilla code has laid out the asset points, every point that would put a prefab on an obstacle is switched off. The
//! check covers the point and the two ends of the random sideways offset (m_fOffsetVariance), so a bush that drifts sideways
//! stays clear as well. Everything else (prefab list, weights, perlin, mirrors, seeds) is the vanilla code.
class GZ_PrefabGeneratorEntity : PrefabGeneratorEntity
{
	[Attribute(defvalue: "1", category: "Obstacles", desc: "[COSTY] Keep clear of objects (a trace of the radius below, nothing of this generator's own output counts)")]
	protected bool m_bGZAvoidObjects;

	[Attribute(defvalue: "0.5", category: "Obstacles", desc: "Radius of the object check in metres", params: "0 inf")]
	protected float m_fGZAvoidObjectsRadius;

	[Attribute(defvalue: "1", category: "Obstacles", desc: "Keep clear of roads, respecting their clearance setting")]
	protected bool m_bGZAvoidRoads;

	[Attribute(defvalue: "1", category: "Obstacles", desc: "Keep clear of rivers, respecting their clearance setting")]
	protected bool m_bGZAvoidRivers;

	[Attribute(defvalue: "1", category: "Obstacles", desc: "Keep clear of power lines, respecting their clearance setting")]
	protected bool m_bGZAvoidPowerLines;

	[Attribute(defvalue: "1", category: "Obstacles", desc: "Keep clear of tracks, respecting their clearance setting")]
	protected bool m_bGZAvoidTracks;

	[Attribute(defvalue: "1", category: "Obstacles", desc: "Keep clear of lakes")]
	protected bool m_bGZAvoidLakes;

#ifdef WORKBENCH

	protected static const float GZ_CHECK_HEIGHT = 100.0;
	protected static const float GZ_AABB_MARGIN = 20.0;

	//------------------------------------------------------------------------------------------------
	protected override void GenerateAssetPoints(notnull array<ref SCR_PrefabGeneratorPointMeta> metas)
	{
		super.GenerateAssetPoints(metas);
		GZ_RemovePointsOnObstacles();
	}

	//------------------------------------------------------------------------------------------------
	//! World position of an asset point plus a sideways offset, the way Generate() places it
	protected vector GZ_PointWorldPos(SCR_PrefabGeneratorAssetPoint point, float sideOffset)
	{
		vector mat[4];
		Math3D.DirectionAndUpMatrix(point.m_vForward, vector.Up, mat);
		vector worldPos = CoordToParent(point.m_vPos + sideOffset * mat[0]);

		WorldEditorAPI worldEditorAPI = _WB_GetEditorAPI();
		if (worldEditorAPI && m_bSnapOffsetShapeToTheGround)
			worldPos[1] = worldEditorAPI.GetTerrainSurfaceY(worldPos[0], worldPos[2]) + m_vShapeOffset[1];
		else
			worldPos += m_vShapeOffset[1] * vector.Up;

		return worldPos;
	}

	//------------------------------------------------------------------------------------------------
	protected void GZ_RemovePointsOnObstacles()
	{
		if (m_aPoints.IsEmpty())
			return;

		bool any = m_bGZAvoidObjects || m_bGZAvoidRoads || m_bGZAvoidRivers || m_bGZAvoidPowerLines || m_bGZAvoidTracks || m_bGZAvoidLakes;
		if (!any)
			return;

		float side = 0;
		if (m_fOffsetVariance != 0)
			side = Math.AbsFloat(m_fOffsetVariance) * 0.5;

		// the box round everything the generator may place
		vector mins = GZ_PointWorldPos(m_aPoints[0], 0);
		vector maxs = mins;
		foreach (SCR_PrefabGeneratorAssetPoint pointA : m_aPoints)
		{
			vector p = GZ_PointWorldPos(pointA, 0);
			for (int axis = 0; axis < 3; axis++)
			{
				if (p[axis] < mins[axis])
					mins[axis] = p[axis];

				if (p[axis] > maxs[axis])
					maxs[axis] = p[axis];
			}
		}

		float margin = GZ_AABB_MARGIN + side + Math.AbsFloat(m_fGap);
		mins[0] = mins[0] - margin;
		mins[2] = mins[2] - margin;
		maxs[0] = maxs[0] + margin;
		maxs[2] = maxs[2] + margin;
		mins[1] = mins[1] - GZ_CHECK_HEIGHT * 0.5;
		maxs[1] = maxs[1] + GZ_CHECK_HEIGHT * 0.5;

		SCR_ObstacleDetector detector = new SCR_ObstacleDetector();
		detector.SetAvoidObjects(m_bGZAvoidObjects);
		detector.SetAvoidObjectsDetectionRadius(m_fGZAvoidObjectsRadius);
		detector.SetAvoidObjectsDetectionHeight(GZ_CHECK_HEIGHT);
		detector.SetAvoidRoads(m_bGZAvoidRoads);
		detector.SetAvoidRivers(m_bGZAvoidRivers);
		detector.SetAvoidPowerLines(m_bGZAvoidPowerLines);
		detector.SetAvoidTracks(m_bGZAvoidTracks);
		detector.SetAvoidLakes(m_bGZAvoidLakes);
		detector.RefreshObstaclesByAABB(mins, maxs);

		// what this generator placed last time is not an obstacle
		array<IEntity> own = {};
		IEntity child = GetChildren();
		while (child)
		{
			own.Insert(child);
			child = child.GetSibling();
		}

		// the sideways offset the vanilla code picks is random: the two ends of its range stand for all of it
		array<float> offsets = { 0 };
		if (side > 0)
		{
			offsets.Insert(-side);
			offsets.Insert(side);
		}

		int removed;
		foreach (SCR_PrefabGeneratorAssetPoint pointB : m_aPoints)
		{
			if (!pointB.m_bDraw)
				continue;

			foreach (float offset : offsets)
			{
				if (detector.HasObstacle(GZ_PointWorldPos(pointB, offset), own))
				{
					pointB.m_bDraw = false;
					removed++;
					break;
				}
			}
		}

		detector.ClearObstacles();
		Print(string.Format("GZ_PrefabGeneratorEntity: %1 of %2 points on an obstacle, left out", removed, m_aPoints.Count()), LogLevel.NORMAL);
	}

#endif // WORKBENCH
}
