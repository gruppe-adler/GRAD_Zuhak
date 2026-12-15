[ComponentEditorProps(category: "GameScripted/Destruction", description: "Tunnel support: each blast brings the roof down by exactly one stage; a collapse can be dug out again")]
class GZ_TunnelCollapseComponentClass : SCR_DestructionMultiPhaseComponentClass
{
	[Attribute("500", UIWidgets.EditBox, "Smallest hit, after the hit zone's multipliers, that moves the support to its next state", category: "Tunnel Collapse")]
	float m_fMinBlastDamage;

	[Attribute("1", UIWidgets.EditBox, "Seconds after a change of state in which further hits count as the same blast", category: "Tunnel Collapse")]
	float m_fSameBlastTime;

	[Attribute("0", UIWidgets.Slider, "Chance that the first blast skips the first fallen state (0 = never, 1 = always)", "0 1 0.05", category: "Tunnel Collapse")]
	float m_fSkipFirstChance;

	[Attribute("0", UIWidgets.EditBox, "Phase number (2 or higher) that is an alternative to the phase before it, e.g. a second breach: going to the phase before it picks one of the two at random, and the one that was not picked is skipped. 0 = no alternative", category: "Tunnel Collapse")]
	int m_iAlternativePhase;

	[Attribute("0.5", UIWidgets.Slider, "Chance that the alternative phase is taken instead of the phase before it", "0 1 0.05", category: "Tunnel Collapse")]
	float m_fAlternativeChance;

	[Attribute("1", UIWidgets.CheckBox, "The last state of this support can be dug out with an entrenching tool", category: "Tunnel Collapse")]
	bool m_bDigWhenLast;

	[Attribute("0", UIWidgets.EditBox, "State digging leaves behind: 0 = rebuilt and standing, 1 = first fallen state, 2 = second (never the last one itself)", category: "Tunnel Collapse")]
	int m_iDugPhase;
}

//------------------------------------------------------------------------------------------------
//! A multi-phase destructible that is not worn down by damage: one blast, one state, however big the charge.
//! The hit zone's multipliers still decide what counts (only explosives, for the supports). The states and their
//! models are the usual damage phases; their health values are not used.
//! DigOut() (GZ_TunnelDigUserAction) takes it back out of the last state, so nobody stays walled in.
class GZ_TunnelCollapseComponent : SCR_DestructionMultiPhaseComponent
{
	protected float m_fLastStepTime = -1000000;

	//------------------------------------------------------------------------------------------------
	override void OnDamage(notnull BaseDamageContext damageContext)
	{
		if (IsProxy() || GetOwner().IsDeleted())
			return;

		GZ_TunnelCollapseComponentClass data = GZ_TunnelCollapseComponentClass.Cast(GetComponentData(GetOwner()));
		HitZone zone = GetDefaultHitZone();
		if (!data || !zone)
			return;

		float maxHealth = zone.GetMaxHealth();
		float lost = maxHealth - zone.GetHealth();
		zone.SetHealth(maxHealth); // it never dies of damage, the states are counted here

		if (lost < data.m_fMinBlastDamage || IsSameBlast(data))
			return;

		int last = GetNumDamagePhases() - 1;
		int phase = GetDamagePhase();
		if (phase >= last)
			return;

		int next = phase + 1;
		if (phase == 0 && next < last && Math.RandomFloat01() < data.m_fSkipFirstChance)
			next++;

		// two alternative phases (two kinds of breach): the one before the alternative is taken with the rest of the chance,
		// from either of them the next state is the one after the pair
		int alt = data.m_iAlternativePhase;
		if (alt >= 2 && alt < last)
		{
			if (phase == alt - 1)
				next = alt + 1;
			else if (next == alt - 1 && Math.RandomFloat01() < data.m_fAlternativeChance)
				next = alt;
		}

		m_fLastStepTime = GetOwner().GetWorld().GetWorldTime();

		SCR_DestructionHitInfo hitInfo = CreateDestructionHitInfo(false, maxHealth, lost, damageContext.damageType, damageContext.hitPosition, damageContext.hitDirection, damageContext.hitNormal);
		if (data.m_eMaterialSoundType > 0)
			SCR_DestructionUtility.PlaySound(GetOwner(), data.m_eMaterialSoundType, GetNumDamagePhases(), phase);

		SCR_DestructionUtility.SpawnDestroyObjects(GetOwner(), data.m_DestroySpawnObjects, hitInfo);
		GoToDamagePhase(next, true);
		ReplicateDestructibleState(next);

		if (data.m_bDestroyChildrenWhenDestroyed)
			DeleteDestructibleChildrenDelayed();

		GetDestructionBaseData().DeleteHitInfo();
	}

	//------------------------------------------------------------------------------------------------
	protected bool IsSameBlast(notnull GZ_TunnelCollapseComponentClass data)
	{
		return GetOwner().GetWorld().GetWorldTime() - m_fLastStepTime < data.m_fSameBlastTime * 1000;
	}

	//------------------------------------------------------------------------------------------------
	//! Is it in the state that shuts the tunnel and may be dug out? (any machine)
	bool CanDig()
	{
		GZ_TunnelCollapseComponentClass data = GZ_TunnelCollapseComponentClass.Cast(GetComponentData(GetOwner()));
		if (!data || !data.m_bDigWhenLast)
			return false;

		int phase = GetDamagePhase();
		return phase > 0 && phase == GetNumDamagePhases() - 1;
	}

	//------------------------------------------------------------------------------------------------
	//! Server: takes the support back to the dug state and tells the clients
	void DigOut()
	{
		if (IsProxy() || !CanDig())
			return;

		GZ_TunnelCollapseComponentClass data = GZ_TunnelCollapseComponentClass.Cast(GetComponentData(GetOwner()));
		int phase = Math.ClampInt(data.m_iDugPhase, 0, GetDamagePhase() - 1);

		// a charge that went off during the digging must not count as the one that brought it down
		m_fLastStepTime = -1000000;

		ApplyDugPhase(phase);
		Rpc(RPC_DugOut, phase);
	}

	//------------------------------------------------------------------------------------------------
	[RplRpc(RplChannel.Reliable, RplRcver.Broadcast)]
	protected void RPC_DugOut(int phase)
	{
		ApplyDugPhase(phase);
	}

	//------------------------------------------------------------------------------------------------
	//! GoToDamagePhase changes no model on the way back to phase 0: the original one is put back here.
	//! Somebody joining later gets phase 0 as the prefab spawns, which is the same.
	protected void ApplyDugPhase(int phase)
	{
		if (phase > 0)
		{
			GoToDamagePhase(phase, false);
			return;
		}

		ResourceName original = GetOriginalResourceName();
		GetGame().GetCallqueue().Remove(ChangeModel);
		GoToDamagePhase(0, false);
		if (!original.IsEmpty())
			ChangeModel(original);
	}
}
