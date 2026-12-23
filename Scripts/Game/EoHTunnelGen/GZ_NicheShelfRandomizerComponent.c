//! Randomizes standalone prop prefabs onto the timber shelves of a Storage Niche plug at play-mode start.
//! All props are real individual prefabs composed dynamically at runtime (never baked into the niche mesh).
//! Uses GZ_Play.In(owner) so it NEVER executes in World Editor and NEVER mutates editor entities.
//! Seeding is deterministic from the niche's world position (plus optional m_iSeedOffset), so every placed
//! niche gets a distinct, repeatable layout with slight position/yaw jitter and zero floating/clipping.

[BaseContainerProps()]
class GZ_NicheShelfDef
{
	[Attribute("0.675", UIWidgets.EditBox, "Shelf top surface height in local space (Enfusion Y, metres)")]
	float m_fShelfY;

	[Attribute("-0.56", UIWidgets.EditBox, "Minimum local X along the shelf (metres)")]
	float m_fMinX;

	[Attribute("0.56", UIWidgets.EditBox, "Maximum local X along the shelf (metres)")]
	float m_fMaxX;

	[Attribute("0.92", UIWidgets.EditBox, "Shelf centre depth in local space (Enfusion Z, metres into niche)")]
	float m_fCenterZ;

	[Attribute("0.11", UIWidgets.EditBox, "Half-depth jitter along local Z (metres)")]
	float m_fJitterZ;

	[Attribute("0.04", UIWidgets.EditBox, "Horizontal jitter along local X per slot (metres)")]
	float m_fJitterX;

	[Attribute("3", UIWidgets.Slider, "Number of prop slots across this shelf", "1 6 1")]
	int m_iSlots;

	[Attribute("0.72", UIWidgets.Slider, "Probability that each slot spawns a prop", "0 1 0.05")]
	float m_fFillChance;
}

[ComponentEditorProps(category: "GRAD Zuhak/Tunnels", description: "Distributes random standalone prop prefabs on storage niche shelves in Play Mode.")]
class GZ_NicheShelfRandomizerComponentClass : ScriptComponentClass
{
}

class GZ_NicheShelfRandomizerComponent : ScriptComponent
{
	[Attribute("", UIWidgets.ResourcePickerThumbnail, "Candidate standalone prop prefabs to place on shelves", "et")]
	protected ref array<ResourceName> m_aPropPrefabs;

	[Attribute("", UIWidgets.Object, "Shelf definitions (local Enfusion X/Y/Z matching the niche timber planks)")]
	protected ref array<ref GZ_NicheShelfDef> m_aShelves;

	[Attribute("0", UIWidgets.EditBox, "Optional seed offset to vary layout independently of world position")]
	protected int m_iSeedOffset;

	[Attribute("1", UIWidgets.CheckBox, "Avoid repeating the same prop prefab in adjacent slots on the same shelf")]
	protected bool m_bAvoidAdjacentDuplicates;

	[Attribute("0.002", UIWidgets.EditBox, "Small vertical sink/offset (metres) so prop bases seat firmly on planks")]
	protected float m_fVerticalOffset;

	protected ref array<IEntity> m_aSpawnedProps = {};
	protected bool m_bPopulated;

	//------------------------------------------------------------------------------------------------
	override void OnPostInit(IEntity owner)
	{
		super.OnPostInit(owner);
		if (!GZ_Play.In(owner))
			return;

		// Defer one frame so parent transforms and world hierarchy are finalized
		GetGame().GetCallqueue().CallLater(PopulateShelves, 0, false, owner);
	}

	//------------------------------------------------------------------------------------------------
	override void OnDelete(IEntity owner)
	{
		ClearSpawnedProps();
		super.OnDelete(owner);
	}

	//------------------------------------------------------------------------------------------------
	protected void ClearSpawnedProps()
	{
		if (!m_aSpawnedProps)
			return;

		if (!GZ_Play.Gone())
		{
			foreach (IEntity prop : m_aSpawnedProps)
			{
				if (prop)
					SCR_EntityHelper.DeleteEntityAndChildren(prop);
			}
		}

		m_aSpawnedProps.Clear();
		m_bPopulated = false;
	}

	//------------------------------------------------------------------------------------------------
	protected int ComputeWorldSeed(IEntity owner)
	{
		vector pos = owner.GetOrigin();
		int ix = Math.Round(pos[0] * 10.0);
		int iy = Math.Round(pos[1] * 10.0);
		int iz = Math.Round(pos[2] * 10.0);

		int h = 216613626;
		h = (h ^ ix) * 16777619;
		h = (h ^ iy) * 16777619;
		h = (h ^ iz) * 16777619;
		h = (h ^ m_iSeedOffset) * 16777619;
		if (h < 0)
			h = -h;
		if (h == 0)
			h = 1337;
		return h;
	}

	//------------------------------------------------------------------------------------------------
	protected void EnsureDefaultShelves()
	{
		if (m_aShelves && !m_aShelves.IsEmpty())
			return;

		m_aShelves = {};
		// Default 3 timber shelves matching TT_Plug_StorageNiche (Enfusion Y = up, Z = +into niche)
		float heights[3] = { 0.675, 1.175, 1.675 };
		int slots[3] = { 3, 4, 3 };
		float fills[3] = { 0.78, 0.72, 0.65 };

		for (int i = 0; i < 3; i++)
		{
			GZ_NicheShelfDef s = new GZ_NicheShelfDef();
			s.m_fShelfY = heights[i];
			s.m_fMinX = -0.54;
			s.m_fMaxX = 0.54;
			s.m_fCenterZ = 0.90;
			s.m_fJitterZ = 0.08;
			s.m_fJitterX = 0.04;
			s.m_iSlots = slots[i];
			s.m_fFillChance = fills[i];
			m_aShelves.Insert(s);
		}
	}

	//------------------------------------------------------------------------------------------------
	protected void PopulateShelves(IEntity owner)
	{
		if (m_bPopulated || !owner || !GZ_Play.In(owner))
			return;

		if (!m_aPropPrefabs || m_aPropPrefabs.IsEmpty())
			return;

		EnsureDefaultShelves();

		BaseWorld world = owner.GetWorld();
		if (!world)
			return;

		vector ownerMat[4];
		owner.GetWorldTransform(ownerMat);

		RandomGenerator rng = new RandomGenerator();
		rng.SetSeed(ComputeWorldSeed(owner));

		int nPrefabs = m_aPropPrefabs.Count();
		int spawned = 0;

		foreach (GZ_NicheShelfDef shelf : m_aShelves)
		{
			if (!shelf || shelf.m_iSlots <= 0)
				continue;

			float span = shelf.m_fMaxX - shelf.m_fMinX;
			float step = span / shelf.m_iSlots;
			int lastIdx = -1;

			for (int slot = 0; slot < shelf.m_iSlots; slot++)
			{
				if (rng.RandFloat01() > shelf.m_fFillChance)
					continue;

				int pick = rng.RandInt(0, nPrefabs);
				if (m_bAvoidAdjacentDuplicates && nPrefabs > 1 && pick == lastIdx)
					pick = (pick + 1 + rng.RandInt(0, nPrefabs - 1)) % nPrefabs;
				lastIdx = pick;

				ResourceName prefab = m_aPropPrefabs[pick];
				if (prefab.IsEmpty())
					continue;

				Resource res = Resource.Load(prefab);
				if (!res || !res.IsValid())
					continue;

				float baseX = shelf.m_fMinX + step * (slot + 0.5);
				float jx = rng.RandFloatXY(-shelf.m_fJitterX, shelf.m_fJitterX);
				float jz = rng.RandFloatXY(-shelf.m_fJitterZ, shelf.m_fJitterZ);
				float localX = Math.Clamp(baseX + jx, shelf.m_fMinX, shelf.m_fMaxX);
				float localY = shelf.m_fShelfY + m_fVerticalOffset;
				float localZ = shelf.m_fCenterZ + jz;

				float yawDeg = rng.RandFloatXY(0.0, 360.0);
				vector localAngles = Vector(yawDeg, 0.0, 0.0);

				vector localMat[4];
				Math3D.AnglesToMatrix(localAngles, localMat);
				localMat[3] = Vector(localX, localY, localZ);

				vector worldMat[4];
				Math3D.MatrixMultiply4(ownerMat, localMat, worldMat);

				EntitySpawnParams params = new EntitySpawnParams();
				params.TransformMode = ETransformMode.WORLD;
				params.Transform = worldMat;

				IEntity prop = GetGame().SpawnEntityPrefab(res, world, params);
				if (prop)
				{
					m_aSpawnedProps.Insert(prop);
					spawned++;
				}
			}
		}

		m_bPopulated = true;
		Print(string.Format("GZ_NicheShelfRandomizer: populated %1 shelf props at %2", spawned, owner.GetOrigin().ToString(1)));
	}
}
