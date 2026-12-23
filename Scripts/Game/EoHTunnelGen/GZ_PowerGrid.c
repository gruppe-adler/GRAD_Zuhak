//! Electricity for the tunnels. One grid for the whole world:
//! - no power box anywhere: the lamps burn, as before
//! - as soon as a box exists: the lamps burn while at least one box is intact and switched on
//! A box that is destroyed (damage or the sabotage action) stays dead; deleting it does not bring the power back.
//! Lamps take part by carrying GZ_PowerLampComponent. Everything is evaluated on each machine from the boxes'
//! replicated state, so nothing is sent per lamp.
class GZ_PowerGrid
{
	protected static ref array<GZ_PowerBoxComponent> s_aBoxes = {};
	protected static ref array<GZ_PowerLampComponent> s_aLamps = {};
	protected static bool s_bHadBox;

	//------------------------------------------------------------------------------------------------
	static bool IsPowered()
	{
		if (!s_bHadBox)
			return true;

		foreach (GZ_PowerBoxComponent box : s_aBoxes)
		{
			if (box && box.Supplies())
				return true;
		}

		return false;
	}

	//------------------------------------------------------------------------------------------------
	static void AddBox(GZ_PowerBoxComponent box)
	{
		s_aBoxes.Insert(box);
		s_bHadBox = true;
		Refresh();
	}

	//------------------------------------------------------------------------------------------------
	static void RemoveBox(GZ_PowerBoxComponent box)
	{
		s_aBoxes.RemoveItem(box);
		ForgetIfEmpty();
		Refresh();
	}

	//------------------------------------------------------------------------------------------------
	static void AddLamp(GZ_PowerLampComponent lamp)
	{
		s_aLamps.Insert(lamp);
	}

	//------------------------------------------------------------------------------------------------
	static void RemoveLamp(GZ_PowerLampComponent lamp)
	{
		s_aLamps.RemoveItem(lamp);
		ForgetIfEmpty();
	}

	//------------------------------------------------------------------------------------------------
	//! The world is about to be torn down (GZ_TunnelPlayHook): forget its boxes and lamps while they still exist. The play
	//! world's entities are freed without OnDelete, and a list left full read freed memory later
	static void ForgetWorld()
	{
		s_aBoxes.Clear();
		s_aLamps.Clear();
		s_bHadBox = false;
	}

	//------------------------------------------------------------------------------------------------
	//! The arrays outlive a play session in the Workbench: an emptied world starts without a grid again
	protected static void ForgetIfEmpty()
	{
		if (s_aBoxes.IsEmpty() && s_aLamps.IsEmpty())
			s_bHadBox = false;
	}

	//------------------------------------------------------------------------------------------------
	static void Refresh()
	{
		bool on = IsPowered();
		foreach (GZ_PowerLampComponent lamp : s_aLamps)
		{
			if (lamp)
				lamp.Apply(on);
		}
	}
}

//------------------------------------------------------------------------------------------------
[ComponentEditorProps(category: "EoH/Tunnels", description: "A lamp fed by the tunnel power grid: its lights, flicker effect and glowing glass go out without power")]
class GZ_PowerLampComponentClass : ScriptComponentClass
{
}

class GZ_PowerLampComponent : ScriptComponent
{
	[Attribute("", UIWidgets.ResourceNamePicker, "Material of the glass while powered", "emat")]
	protected ResourceName m_sGlassOn;

	[Attribute("", UIWidgets.ResourceNamePicker, "Material of the glass without power", "emat")]
	protected ResourceName m_sGlassOff;

	protected bool m_bOn = true;

	//------------------------------------------------------------------------------------------------
	override void OnPostInit(IEntity owner)
	{
		super.OnPostInit(owner);
		if (!GZ_Play.In(owner))
			return;

		GZ_PowerGrid.AddLamp(this);

		// the child lights are not there yet
		GetGame().GetCallqueue().CallLater(ApplyCurrent, 100);
	}

	//------------------------------------------------------------------------------------------------
	override void OnDelete(IEntity owner)
	{
		if (GetGame() && GetGame().GetCallqueue())
			GetGame().GetCallqueue().Remove(ApplyCurrent);

		GZ_PowerGrid.RemoveLamp(this);
		super.OnDelete(owner);
	}

	//------------------------------------------------------------------------------------------------
	protected void ApplyCurrent()
	{
		bool on = GZ_PowerGrid.IsPowered();
		if (!on)
			Apply(false);
	}

	//------------------------------------------------------------------------------------------------
	void Apply(bool on)
	{
		IEntity owner = GetOwner();
		if (!owner || on == m_bOn)
			return;

		m_bOn = on;

		// a lamp that has been shot out stays dark when the power comes back
		SCR_DestructionMultiPhaseComponent destruction = SCR_DestructionMultiPhaseComponent.Cast(owner.FindComponent(SCR_DestructionMultiPhaseComponent));
		bool broken = destruction && destruction.GetDamagePhase() > 0;
		if (broken && on)
			return;

		IEntity child = owner.GetChildren();
		while (child)
		{
			LightEntity light = LightEntity.Cast(child);
			if (light)
				light.SetEnabled(on);

			ParticleEffectEntity effect = ParticleEffectEntity.Cast(child);
			if (effect)
			{
				if (on)
					effect.Play();
				else
					effect.Stop();
			}

			child = child.GetSibling();
		}

		// and keeps its broken model as it is
		if (!broken)
			SetGlass(owner, on);
	}

	//------------------------------------------------------------------------------------------------
	protected void SetGlass(IEntity owner, bool on)
	{
		ResourceName material = m_sGlassOff;
		if (on)
			material = m_sGlassOn;

		if (material.IsEmpty() || System.IsConsoleApp())
			return;

		VObject mesh = owner.GetVObject();
		if (!mesh)
			return;

		string materials[256];
		int count = mesh.GetMaterials(materials);
		string remap;
		for (int i = 0; i < count; i++)
		{
			string name = materials[i];
			name.ToLower();
			if (name.Contains("glass"))
				remap += string.Format("$remap '%1' '%2';", materials[i], material);
		}

		if (!remap.IsEmpty())
			owner.SetObject(mesh, remap);
	}
}

//------------------------------------------------------------------------------------------------
[ComponentEditorProps(category: "EoH/Tunnels", description: "Power box of the tunnel grid: switch it, or destroy it for good")]
class GZ_PowerBoxComponentClass : ScriptComponentClass
{
}

class GZ_PowerBoxComponent : ScriptComponent
{
	[Attribute("1", UIWidgets.CheckBox, "Switched on when the mission starts")]
	protected bool m_bStartOn;

	[RplProp(onRplName: "OnSwitched")]
	protected bool m_bSwitchedOn;

	//------------------------------------------------------------------------------------------------
	override void OnPostInit(IEntity owner)
	{
		super.OnPostInit(owner);
		if (!GZ_Play.In(owner))
			return;

		m_bSwitchedOn = m_bStartOn;
		GZ_PowerGrid.AddBox(this);
	}

	//------------------------------------------------------------------------------------------------
	override void OnDelete(IEntity owner)
	{
		GZ_PowerGrid.RemoveBox(this);
		super.OnDelete(owner);
	}

	//------------------------------------------------------------------------------------------------
	protected GZ_PowerBoxDestructionComponent GetDestruction()
	{
		return GZ_PowerBoxDestructionComponent.Cast(GetOwner().FindComponent(GZ_PowerBoxDestructionComponent));
	}

	//------------------------------------------------------------------------------------------------
	bool IsDestroyed()
	{
		GZ_PowerBoxDestructionComponent destruction = GetDestruction();
		return destruction && destruction.GetDamagePhase() > 0;
	}

	//------------------------------------------------------------------------------------------------
	bool IsSwitchedOn()
	{
		return m_bSwitchedOn;
	}

	//------------------------------------------------------------------------------------------------
	bool Supplies()
	{
		return m_bSwitchedOn && GetOwner() && !IsDestroyed();
	}

	//------------------------------------------------------------------------------------------------
	//! Server
	void Toggle()
	{
		// the action also runs on clients; they get the state from the server
		RplComponent rpl = RplComponent.Cast(GetOwner().FindComponent(RplComponent));
		if ((rpl && rpl.IsProxy()) || IsDestroyed())
			return;

		m_bSwitchedOn = !m_bSwitchedOn;
		Replication.BumpMe();
		OnSwitched();
	}

	//------------------------------------------------------------------------------------------------
	//! Server
	void Sabotage()
	{
		GZ_PowerBoxDestructionComponent destruction = GetDestruction();
		if (destruction)
			destruction.Wreck();
	}

	//------------------------------------------------------------------------------------------------
	protected void OnSwitched()
	{
		GZ_PowerGrid.Refresh();
	}
}

//------------------------------------------------------------------------------------------------
[ComponentEditorProps(category: "GameScripted/Destruction", description: "Destruction of a tunnel power box: tells the grid when the box is gone")]
class GZ_PowerBoxDestructionComponentClass : SCR_DestructionMultiPhaseComponentClass
{
}

class GZ_PowerBoxDestructionComponent : SCR_DestructionMultiPhaseComponent
{
	//------------------------------------------------------------------------------------------------
	//! Runs on the server and on clients, whatever brought the box down
	override void GoToDamagePhase(int damagePhase, bool delayMeshChange)
	{
		super.GoToDamagePhase(damagePhase, delayMeshChange);
		GZ_PowerGrid.Refresh();
	}

	//------------------------------------------------------------------------------------------------
	//! Server: destroys the box without a weapon
	void Wreck()
	{
		if (IsProxy() || GetDamagePhase() > 0 || GetNumDamagePhases() < 2)
			return;

		GZ_PowerBoxDestructionComponentClass data = GZ_PowerBoxDestructionComponentClass.Cast(GetComponentData(GetOwner()));
		HitZone zone = GetDefaultHitZone();
		if (!data || !zone)
			return;

		vector position = GetOwner().GetOrigin();
		SCR_DestructionHitInfo hitInfo = CreateDestructionHitInfo(false, zone.GetMaxHealth(), zone.GetMaxHealth(), EDamageType.KINETIC, position, vector.Forward, vector.Forward);
		if (data.m_eMaterialSoundType > 0)
			SCR_DestructionUtility.PlaySound(GetOwner(), data.m_eMaterialSoundType, GetNumDamagePhases(), 0);

		SCR_DestructionUtility.SpawnDestroyObjects(GetOwner(), data.m_DestroySpawnObjects, hitInfo);
		GoToDamagePhase(1, false);
		ReplicateDestructibleState(1);
		GetDestructionBaseData().DeleteHitInfo();
	}
}

//------------------------------------------------------------------------------------------------
class GZ_PowerSwitchUserAction : ScriptedUserAction
{
	protected GZ_PowerBoxComponent m_Box;

	//------------------------------------------------------------------------------------------------
	override void Init(IEntity pOwnerEntity, GenericComponent pManagerComponent)
	{
		m_Box = GZ_PowerBoxComponent.Cast(pOwnerEntity.FindComponent(GZ_PowerBoxComponent));
	}

	//------------------------------------------------------------------------------------------------
	override bool CanBeShownScript(IEntity user)
	{
		return m_Box && !m_Box.IsDestroyed();
	}

	//------------------------------------------------------------------------------------------------
	override bool GetActionNameScript(out string outName)
	{
		if (m_Box && m_Box.IsSwitchedOn())
			outName = "Switch power off";
		else
			outName = "Switch power on";

		return true;
	}

	//------------------------------------------------------------------------------------------------
	override void PerformAction(IEntity pOwnerEntity, IEntity pUserEntity)
	{
		if (m_Box)
			m_Box.Toggle();
	}
}

//------------------------------------------------------------------------------------------------
class GZ_PowerSabotageUserAction : ScriptedUserAction
{
	protected GZ_PowerBoxComponent m_Box;

	//------------------------------------------------------------------------------------------------
	override void Init(IEntity pOwnerEntity, GenericComponent pManagerComponent)
	{
		m_Box = GZ_PowerBoxComponent.Cast(pOwnerEntity.FindComponent(GZ_PowerBoxComponent));
	}

	//------------------------------------------------------------------------------------------------
	override bool CanBeShownScript(IEntity user)
	{
		return m_Box && !m_Box.IsDestroyed();
	}

	//------------------------------------------------------------------------------------------------
	override bool GetActionNameScript(out string outName)
	{
		outName = "Destroy power box";
		return true;
	}

	//------------------------------------------------------------------------------------------------
	override void PerformAction(IEntity pOwnerEntity, IEntity pUserEntity)
	{
		if (m_Box)
			m_Box.Sabotage();
	}
}
