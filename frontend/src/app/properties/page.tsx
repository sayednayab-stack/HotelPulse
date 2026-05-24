"use client";

import { useState, useEffect } from "react";
import { Building2, Plus, Search, MapPin, BedDouble, DollarSign, X, TrendingUp, RefreshCw, Star } from "lucide-react";
import { api } from "@/lib/api-client";

export default function PropertiesPage() {
  const [properties, setProperties] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [showAddForm, setShowAddForm] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [generatingFor, setGeneratingFor] = useState<string | null>(null);
  const [form, setForm] = useState({
    name: "", city: "", state: "", country: "India",
    total_rooms: "", avg_room_rate: "", star_rating: "4", chain_group: "",
  });

  async function loadProperties() {
    setLoading(true);
    try {
      const data = await api.properties.list();
      setProperties(data || []);
    } catch {
      setProperties([]);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => { loadProperties(); }, []);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!form.name || !form.city || !form.state || !form.total_rooms) return;
    setSubmitting(true);
    try {
      await api.properties.create({
        name: form.name,
        city: form.city,
        state: form.state,
        country: form.country,
        total_rooms: parseInt(form.total_rooms),
        avg_room_rate: form.avg_room_rate ? parseFloat(form.avg_room_rate) : null,
        star_rating: form.star_rating ? parseInt(form.star_rating) : null,
        chain_group: form.chain_group || null,
      });
      setShowAddForm(false);
      setForm({ name: "", city: "", state: "", country: "India", total_rooms: "", avg_room_rate: "", star_rating: "4", chain_group: "" });
      await loadProperties();
    } catch {
      // ignore
    } finally {
      setSubmitting(false);
    }
  }

  async function handleGenerateForecast(propId: string) {
    setGeneratingFor(propId);
    try {
      await api.properties.generateForecast(propId);
      await loadProperties();
    } catch {
      // ignore
    } finally {
      setGeneratingFor(null);
    }
  }

  const filtered = properties.filter((p) => {
    if (!searchQuery) return true;
    const q = searchQuery.toLowerCase();
    return p.name?.toLowerCase().includes(q) || p.city?.toLowerCase().includes(q);
  });

  return (
    <div className="space-y-6 animate-fade-in">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Properties</h1>
          <p className="text-sm text-gray-400 mt-0.5">
            {properties.length > 0 ? `${properties.length} hotel${properties.length > 1 ? "s" : ""} registered` : "Manage your hotel portfolio"}
          </p>
        </div>
        <button onClick={() => setShowAddForm(true)} className="btn-primary">
          <Plus className="h-4 w-4" />
          Add Property
        </button>
      </div>

      {/* Search & Filter */}
      {properties.length > 0 && (
        <div className="flex items-center gap-3">
          <div className="relative flex-1 max-w-sm">
            <Search className="absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-gray-400" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search by name or city…"
              className="input pl-9"
            />
          </div>
        </div>
      )}

      {loading ? (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {[...Array(3)].map((_, i) => <div key={i} className="h-48 rounded-xl shimmer" />)}
        </div>
      ) : filtered.length > 0 ? (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {filtered.map((prop) => (
            <div key={prop.id} className="card p-5 hover:shadow-card-md transition-all duration-200">
              <div className="flex items-start justify-between mb-3">
                <div className="flex items-center gap-3">
                  <div className="rounded-xl bg-brand-50 p-2.5">
                    <Building2 className="h-5 w-5 text-brand-600" />
                  </div>
                  <div>
                    <h3 className="text-sm font-semibold text-gray-900 leading-tight">{prop.name}</h3>
                    {prop.chain_group && <p className="text-[11px] text-gray-400">{prop.chain_group}</p>}
                  </div>
                </div>
                <span className={`badge ${prop.is_active ? "badge-success" : "badge-warning"}`}>
                  {prop.is_active ? "Active" : "Inactive"}
                </span>
              </div>

              <div className="space-y-2 mt-4">
                <div className="flex items-center gap-2 text-xs text-gray-600">
                  <MapPin className="h-3.5 w-3.5 text-gray-400 flex-shrink-0" />
                  {prop.city}, {prop.state}
                  {prop.tier && <span className="ml-auto text-[11px] text-gray-400">{prop.tier}</span>}
                </div>
                <div className="flex items-center gap-2 text-xs text-gray-600">
                  <BedDouble className="h-3.5 w-3.5 text-gray-400 flex-shrink-0" />
                  {prop.total_rooms} rooms
                  {prop.star_rating && (
                    <span className="flex items-center gap-0.5 ml-2 text-amber-500">
                      <Star className="h-3 w-3 fill-current" />
                      {prop.star_rating}-star
                    </span>
                  )}
                </div>
                {prop.avg_room_rate && (
                  <div className="flex items-center gap-2 text-xs text-gray-600">
                    <DollarSign className="h-3.5 w-3.5 text-gray-400 flex-shrink-0" />
                    ₹{prop.avg_room_rate.toLocaleString()} avg rate
                  </div>
                )}
              </div>

              <div className="mt-4 pt-4 border-t border-gray-100 flex items-center gap-2">
                <button
                  onClick={() => handleGenerateForecast(prop.id)}
                  disabled={generatingFor === prop.id}
                  className="flex-1 flex items-center justify-center gap-1.5 rounded-lg bg-brand-50 text-brand-700 hover:bg-brand-100 text-xs font-semibold py-2 transition-colors disabled:opacity-50"
                >
                  <RefreshCw className={`h-3.5 w-3.5 ${generatingFor === prop.id ? "animate-spin" : ""}`} />
                  {generatingFor === prop.id ? "Running ML..." : "Generate Forecast"}
                </button>
                <a
                  href={`/forecasts?property_id=${prop.id}`}
                  className="flex items-center gap-1 rounded-lg border border-gray-200 text-gray-600 hover:border-gray-300 text-xs font-medium py-2 px-3 transition-colors"
                >
                  <TrendingUp className="h-3.5 w-3.5" />
                  Forecasts
                </a>
              </div>
            </div>
          ))}
        </div>
      ) : (
        /* Empty State */
        <div className="card py-20 text-center animate-scale-in">
          <div className="mx-auto w-20 h-20 rounded-2xl bg-gray-100 flex items-center justify-center mb-5">
            <Building2 className="h-10 w-10 text-gray-300" />
          </div>
          <h3 className="text-lg font-semibold text-gray-900">No properties yet</h3>
          <p className="mt-2 text-sm text-gray-500 max-w-sm mx-auto leading-relaxed">
            Add your first hotel property to start receiving demand forecasts and
            surge alerts tailored to your location.
          </p>
          <div className="mt-8 grid grid-cols-1 sm:grid-cols-3 gap-4 max-w-xl mx-auto text-left">
            {[
              { icon: MapPin, color: "text-brand-500 bg-brand-50", title: "Location-aware", desc: "Signals filtered by your city" },
              { icon: BedDouble, color: "text-green-500 bg-green-50", title: "Room-level data", desc: "Forecasts per room type" },
              { icon: DollarSign, color: "text-pulse-500 bg-pulse-50", title: "Revenue optimised", desc: "Smart pricing recommendations" },
            ].map(({ icon: Icon, color, title, desc }) => (
              <div key={title} className="flex items-start gap-3 rounded-xl border border-gray-100 p-4">
                <div className={`rounded-lg p-2 ${color} flex-shrink-0`}><Icon className="h-4 w-4" /></div>
                <div>
                  <p className="text-xs font-semibold text-gray-800">{title}</p>
                  <p className="text-[11px] text-gray-400 mt-0.5">{desc}</p>
                </div>
              </div>
            ))}
          </div>
          <button onClick={() => setShowAddForm(true)} className="mt-8 btn-primary mx-auto">
            <Plus className="h-4 w-4" />
            Add Your First Property
          </button>
        </div>
      )}

      {/* Add Property Modal */}
      {showAddForm && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-sm animate-fade-in">
          <div className="w-full max-w-lg rounded-2xl bg-white shadow-card-lg animate-scale-in mx-4">
            <div className="flex items-center justify-between px-6 py-5 border-b border-gray-100">
              <div className="flex items-center gap-3">
                <div className="rounded-xl bg-brand-50 p-2"><Building2 className="h-5 w-5 text-brand-600" /></div>
                <div>
                  <h3 className="text-base font-semibold text-gray-900">Add Property</h3>
                  <p className="text-xs text-gray-400">Register a new hotel property</p>
                </div>
              </div>
              <button onClick={() => setShowAddForm(false)} className="rounded-lg p-2 text-gray-400 hover:bg-gray-100 hover:text-gray-600 transition-colors">
                <X className="h-4 w-4" />
              </button>
            </div>
            <form onSubmit={handleSubmit} className="px-6 py-5 space-y-4">
              <div>
                <label className="block text-xs font-semibold text-gray-700 mb-1.5">Property Name *</label>
                <input required type="text" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="e.g., The Grand Palace Hotel" className="input" />
              </div>
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-semibold text-gray-700 mb-1.5">City *</label>
                  <input required type="text" value={form.city} onChange={(e) => setForm({ ...form, city: e.target.value })} placeholder="e.g., Jaipur" className="input" />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-gray-700 mb-1.5">State *</label>
                  <input required type="text" value={form.state} onChange={(e) => setForm({ ...form, state: e.target.value })} placeholder="e.g., Rajasthan" className="input" />
                </div>
              </div>
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-semibold text-gray-700 mb-1.5">Total Rooms *</label>
                  <input required type="number" min="1" value={form.total_rooms} onChange={(e) => setForm({ ...form, total_rooms: e.target.value })} placeholder="e.g., 150" className="input" />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-gray-700 mb-1.5">Star Rating</label>
                  <select className="input bg-white" value={form.star_rating} onChange={(e) => setForm({ ...form, star_rating: e.target.value })}>
                    <option value="3">3 Star</option>
                    <option value="4">4 Star</option>
                    <option value="5">5 Star</option>
                  </select>
                </div>
              </div>
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-semibold text-gray-700 mb-1.5">Avg Room Rate (₹)</label>
                  <input type="number" min="0" value={form.avg_room_rate} onChange={(e) => setForm({ ...form, avg_room_rate: e.target.value })} placeholder="e.g., 5000" className="input" />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-gray-700 mb-1.5">Chain / Group</label>
                  <input type="text" value={form.chain_group} onChange={(e) => setForm({ ...form, chain_group: e.target.value })} placeholder="e.g., Taj, ITC" className="input" />
                </div>
              </div>
              <div className="flex justify-end gap-3 pt-2 border-t border-gray-100">
                <button type="button" onClick={() => setShowAddForm(false)} className="btn-secondary">Cancel</button>
                <button type="submit" disabled={submitting} className="btn-primary">
                  <Building2 className="h-4 w-4" />
                  {submitting ? "Adding..." : "Add Property"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
