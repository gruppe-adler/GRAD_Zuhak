//! Hanging cloth prop attached to a GZ_ClotheslineComponent.
//! Handles secondary spring-damper wind swing, bullet-hit angular kick, and shot-off detachment + fallen debris.

[ComponentEditorProps(category: "Shashpul/Clothesline", description: "Hanging cloth prop on a clothesline: secondary wind swing + shot-off debris")]
class GZ_HangingClothComponentClass : ScriptComponentClass
{
}

class GZ_HangingClothComponent : ScriptComponent
{
	[Attribute("-1", UIWidgets.Slider, "Normalized position along rope (0.08..0.92), or -1 to auto-space", "-1 1 0.01")]
	float m_fRopeU;

	[Attribute("1.0", UIWidgets.Slider, "Wind flexibility (0.4 = heavy wool, 1.0 = linen, 1.6 = light scarf)", "0.2 2.5 0.05")]
	float m_fWindWeight;

	[Attribute("4.5", UIWidgets.Slider, "Pendulum spring stiffness", "0.5 16 0.1")]
	float m_fStiffness;

	[Attribute("1.8", UIWidgets.Slider, "Pendulum damping", "0.2 8 0.1")]
	float m_fDamping;

	[Attribute("", UIWidgets.ResourceNamePicker, "Fallen crumpled cloth prefab spawned when shot off", "et")]
	ResourceName m_sFallenPrefab;

	[Attribute("", UIWidgets.ResourceNamePicker, "Torn AlphaTest material swapped on first hit (see-through bullet holes)", "emat")]
	ResourceName m_sTornMaterial;

	[Attribute("", UIWidgets.ResourceNamePicker, "Cloth material remapped onto the fallen debris pile", "emat")]
	ResourceName m_sFallenMaterial;

	[Attribute("0.65", UIWidgets.Slider, "Health fraction below which the garment visibly rips/tears", "0.05 0.95 0.05")]
	float m_fTearHealthRatio;

	// Runtime state (client-side visual simulation)
	protected float m_fLocalRoll;
	protected float m_fAngVel;
	protected float m_fPhaseOffset;
	protected bool m_bDetached;
	protected bool m_bTorn;
	protected vector m_vBaseRight;
	protected vector m_vBaseUp;
	protected vector m_vBaseFwd;
	protected vector m_vBaseLocalPos;

	// Skinned bone chain for smooth cloth vertex bending (optional; falls back to subtle rigid sway if unrigged)
	protected bool m_bBonesChecked;
	protected bool m_bHasBones;
	protected TNodeId m_BoneTorso1 = -1;
	protected TNodeId m_BoneTorso2 = -1;
	protected TNodeId m_BoneTorso3 = -1;
	protected TNodeId m_BoneSleeveL = -1;
	protected TNodeId m_BoneSleeveR = -1;

	//------------------------------------------------------------------------------------------------
	override void OnPostInit(IEntity owner)
	{
		super.OnPostInit(owner);
		vector pos = owner.GetOrigin();
		m_fPhaseOffset = Math.Mod(Math.AbsFloat(pos[0] * 1.73 + pos[2] * 2.41 + pos[1] * 0.91), Math.PI2);
		m_vBaseRight = Vector(1, 0, 0);
		m_vBaseUp = Vector(0, 1, 0);
		m_vBaseFwd = Vector(0, 0, 1);
	}

	//------------------------------------------------------------------------------------------------
	void SetRopeAnchor(vector localPos, vector chordRight, vector chordUp, vector chordFwd)
	{
		m_vBaseLocalPos = localPos;
		m_vBaseRight = chordRight;
		m_vBaseUp = chordUp;
		m_vBaseFwd = chordFwd;
	}

	//------------------------------------------------------------------------------------------------
	bool IsDetached()
	{
		return m_bDetached;
	}

	//------------------------------------------------------------------------------------------------
	bool IsTorn()
	{
		return m_bTorn;
	}

	//------------------------------------------------------------------------------------------------
	protected void RemapClothMaterial(IEntity target, ResourceName newMat)
	{
		if (!target || newMat.IsEmpty() || System.IsConsoleApp())
			return;

		VObject mesh = target.GetVObject();
		if (!mesh)
			return;

		string materials[64];
		int count = mesh.GetMaterials(materials);
		string remap;
		for (int i = 0; i < count; i++)
		{
			string lower = materials[i];
			lower.ToLower();
			if (lower.Contains("cloth") || lower.Contains("rug") || lower.Contains("dress") || lower.Contains("shawl") || lower.Contains("dupatta"))
				remap += string.Format("$remap '%1' '%2';", materials[i], newMat);
		}

		if (!remap.IsEmpty())
			target.SetObject(mesh, remap);
	}

	//------------------------------------------------------------------------------------------------
	//! Swap hanging garment to its AlphaTest ripped/perforated material on first hit
	void ApplyTornState()
	{
		if (m_bTorn || m_bDetached)
			return;

		m_bTorn = true;
		RemapClothMaterial(GetOwner(), m_sTornMaterial);
	}

	//------------------------------------------------------------------------------------------------
	//! Kick the hanging garment when grazed or hit by a bullet/blast
	void ApplyHitImpulse(float impulseRadPerSec)
	{
		if (m_bDetached)
			return;

		m_fAngVel = Math.Clamp(m_fAngVel + impulseRadPerSec, -8.0, 8.0);
	}

	//------------------------------------------------------------------------------------------------
	protected void CacheClothBones(IEntity owner)
	{
		m_bBonesChecked = true;
		Animation anim = owner.GetAnimation();
		if (!anim)
			return;

		m_BoneTorso1 = anim.GetBoneIndex("torso_1");
		m_BoneTorso2 = anim.GetBoneIndex("torso_2");
		m_BoneTorso3 = anim.GetBoneIndex("torso_3");
		m_BoneSleeveL = anim.GetBoneIndex("sleeve_L");
		m_BoneSleeveR = anim.GetBoneIndex("sleeve_R");

		m_bHasBones = (m_BoneTorso1 != -1 || m_BoneTorso2 != -1 || m_BoneTorso3 != -1);
		if (m_bHasBones)
		{
			Print(string.Format("[GZ_HangingCloth] Skinned bones bound: t1=%1 t2=%2 t3=%3 sL=%4 sR=%5",
				m_BoneTorso1, m_BoneTorso2, m_BoneTorso3, m_BoneSleeveL, m_BoneSleeveR), LogLevel.NORMAL);
		}
	}

	//------------------------------------------------------------------------------------------------
	//! Advance secondary cloth bend + traveling wave through the 6-bone skinning chain
	void StepSwing(float dt, float targetSecondaryRoll, float gustPhase)
	{
		if (m_bDetached)
			return;

		IEntity owner = GetOwner();
		if (!owner)
			return;

		if (!m_bBonesChecked)
			CacheClothBones(owner);

		// Add per-garment organic gust flutter so neighbouring clothes never move in lockstep
		float gust = Math.Sin(gustPhase * 1.35 + m_fPhaseOffset) * 0.14
			+ Math.Sin(gustPhase * 2.65 + m_fPhaseOffset * 1.7) * 0.07;
		float desired = Math.Clamp((targetSecondaryRoll + gust) * m_fWindWeight, -0.75, 0.75);

		float accel = (desired - m_fLocalRoll) * m_fStiffness - m_fAngVel * m_fDamping;
		m_fAngVel += accel * dt;
		m_fLocalRoll = Math.Clamp(m_fLocalRoll + m_fAngVel * dt, -0.85, 0.85);

		if (m_bHasBones)
		{
			// Keep the top pin pivot subtle (~15% of wind angle) so clothespins stay vertical on the rope
			float pinRoll = m_fLocalRoll * 0.18;
			float c = Math.Cos(pinRoll);
			float s = Math.Sin(pinRoll);
			vector mat[4];
			mat[0] = m_vBaseRight * c + m_vBaseUp * s;
			mat[1] = m_vBaseUp * c - m_vBaseRight * s;
			mat[2] = m_vBaseFwd;
			mat[3] = m_vBaseLocalPos;
			owner.SetLocalTransform(mat);

			// Traveling cloth wave down torso_1 -> torso_2 -> torso_3 (SetBone angles are in RADIANS!)
			// Keep each bone's bend gentle (0.08 - 0.28 rad = ~5 - 16 deg) so the chain forms a smooth fabric curve
			float baseRad = m_fLocalRoll * 0.45;
			float wave1 = Math.Sin(gustPhase * 1.9 + m_fPhaseOffset) * 0.055 * m_fWindWeight;
			float wave2 = Math.Sin(gustPhase * 1.9 + m_fPhaseOffset - 0.85) * 0.095 * m_fWindWeight;
			float wave3 = Math.Sin(gustPhase * 1.9 + m_fPhaseOffset - 1.70) * 0.140 * m_fWindWeight;
			float twist2 = Math.Sin(gustPhase * 1.55 + m_fPhaseOffset + 0.5) * 0.040 * m_fWindWeight;
			float twist3 = Math.Sin(gustPhase * 2.15 + m_fPhaseOffset - 0.9) * 0.070 * m_fWindWeight;

			if (m_BoneTorso1 != -1)
				owner.SetBone(m_BoneTorso1, Vector(0, 0, Math.Clamp(baseRad * 0.35 + wave1, -0.22, 0.22)), vector.Zero, 1.0);
			if (m_BoneTorso2 != -1)
				owner.SetBone(m_BoneTorso2, Vector(0, twist2, Math.Clamp(baseRad * 0.45 + wave2, -0.28, 0.28)), vector.Zero, 1.0);
			if (m_BoneTorso3 != -1)
				owner.SetBone(m_BoneTorso3, Vector(0, twist3, Math.Clamp(baseRad * 0.55 + wave3, -0.35, 0.35)), vector.Zero, 1.0);

			// Independent fluttering sleeves with distinct phase offsets (in radians)
			float slWave = Math.Sin(gustPhase * 2.4 + m_fPhaseOffset + 1.1) * 0.11 * m_fWindWeight;
			float srWave = Math.Sin(gustPhase * 2.2 + m_fPhaseOffset - 1.3) * 0.11 * m_fWindWeight;
			if (m_BoneSleeveL != -1)
				owner.SetBone(m_BoneSleeveL, Vector(0, slWave * 0.25, Math.Clamp(baseRad * 0.60 + slWave, -0.32, 0.32)), vector.Zero, 1.0);
			if (m_BoneSleeveR != -1)
				owner.SetBone(m_BoneSleeveR, Vector(0, -srWave * 0.25, Math.Clamp(baseRad * 0.60 + srWave, -0.32, 0.32)), vector.Zero, 1.0);

			owner.Update();
			return;
		}

		// Fallback for unrigged props: gentler rigid tilt (clamped to +/- 22 deg so it never looks like a horizontal brick)
		float clampedRoll = Math.Clamp(m_fLocalRoll * 0.45, -0.38, 0.38);
		float cf = Math.Cos(clampedRoll);
		float sf = Math.Sin(clampedRoll);
		vector fmat[4];
		fmat[0] = m_vBaseRight * cf + m_vBaseUp * sf;
		fmat[1] = m_vBaseUp * cf - m_vBaseRight * sf;
		fmat[2] = m_vBaseFwd;
		fmat[3] = m_vBaseLocalPos;
		owner.SetLocalTransform(fmat);
		owner.Update();
	}

	//------------------------------------------------------------------------------------------------
	//! Called on server and clients when the garment is shot off / destroyed
	void DetachAndDrop(vector hitDir)
	{
		if (m_bDetached)
			return;

		m_bDetached = true;
		IEntity owner = GetOwner();
		if (!owner)
			return;

		vector worldMat[4];
		owner.GetWorldTransform(worldMat);
		// Spawn fallen cloth centered slightly below the clothespins (mid-torso height)
		vector dropPos = worldMat[3] - worldMat[1] * 0.45;

		// Hide hanging garment and disable its FireGeo collision
		owner.ClearFlags(EntityFlags.VISIBLE, true);
		Physics phys = owner.GetPhysics();
		if (phys)
			phys.SetInteractionLayer(0);

		// Spawn local physical debris on clients / standalone (zero network physics traffic)
		if (m_sFallenPrefab.IsEmpty() || System.IsConsoleApp())
			return;

		Resource res = Resource.Load(m_sFallenPrefab);
		if (!res || !res.IsValid())
			return;

		EntitySpawnParams params = new EntitySpawnParams();
		params.TransformMode = ETransformMode.WORLD;
		Math3D.MatrixIdentity4(params.Transform);
		params.Transform[3] = dropPos;

		IEntity debris = GetGame().SpawnEntityPrefabLocal(res, owner.GetWorld(), params);
		if (!debris)
			return;

		if (!m_sFallenMaterial.IsEmpty())
			RemapClothMaterial(debris, m_sFallenMaterial);
		else if (!m_sTornMaterial.IsEmpty())
			RemapClothMaterial(debris, m_sTornMaterial);

		Physics dPhys = debris.GetPhysics();
		if (dPhys)
		{
			dPhys.ChangeSimulationState(SimulationState.SIMULATION);
			dPhys.EnableGravity(true);
			vector vel = hitDir * 1.2 + Vector(0, -0.8, 0);
			dPhys.SetVelocity(vel);
			dPhys.SetAngularVelocity(Vector(1.5, 0.8, -1.2));
		}
	}
}

//------------------------------------------------------------------------------------------------
[ComponentEditorProps(category: "Shashpul/Clothesline", description: "Damage handler for a hanging cloth prop: kicks on hit, detaches and drops debris when destroyed")]
class GZ_HangingClothDestructionComponentClass : SCR_DamageManagerComponentClass
{
}

class GZ_HangingClothDestructionComponent : SCR_DamageManagerComponent
{
	protected vector m_vLastHitDir = vector.Zero;

	//------------------------------------------------------------------------------------------------
	override void OnDamage(notnull BaseDamageContext damageContext)
	{
		super.OnDamage(damageContext);
		m_vLastHitDir = damageContext.hitDirection;
		Print(string.Format("[GZ_HangingCloth] OnDamage: dmg=%1 state=%2", damageContext.damageValue, GetState()), LogLevel.NORMAL);

		IEntity owner = GetOwner();
		if (!owner)
			return;

		GZ_HangingClothComponent cloth = GZ_HangingClothComponent.Cast(owner.FindComponent(GZ_HangingClothComponent));
		if (!cloth || cloth.IsDetached())
			return;

		// Kick the garment in the direction of the bullet impact
		vector localDir = owner.VectorToLocal(damageContext.hitDirection);
		float sign = 1.0;
		if (localDir[0] < 0)
			sign = -1.0;

		float kick = Math.Clamp(damageContext.damageValue * 0.12, 1.0, 4.5) * sign;
		cloth.ApplyHitImpulse(kick);

		// Trigger visible see-through torn/ripped state once health drops below threshold
		if (!cloth.IsTorn() && GetHealthScaled() <= cloth.m_fTearHealthRatio)
			cloth.ApplyTornState();
	}

	//------------------------------------------------------------------------------------------------
	override void OnDamageStateChanged(EDamageState newState, EDamageState previousDamageState, bool isJIP)
	{
		super.OnDamageStateChanged(newState, previousDamageState, isJIP);
		if (newState != EDamageState.DESTROYED)
			return;

		IEntity owner = GetOwner();
		if (!owner)
			return;

		GZ_HangingClothComponent cloth = GZ_HangingClothComponent.Cast(owner.FindComponent(GZ_HangingClothComponent));
		if (cloth)
			cloth.DetachAndDrop(m_vLastHitDir);
	}
}
