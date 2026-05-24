"use client";

import { useState } from "react";
import { Building2, Plus, Search, MapPin, BedDouble, DollarSign, X } from "lucide-react";

export default function PropertiesPage() {
  const [showAddForm, setShowAddForm] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");

  return (
    <div className="space-y-6 animate-fade-in">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Properties</h1>
          <p className="text-sm text-gray-400 mt-0.5">
            Manage your hotel portfolio and configurations
          </p>
        </div>
        <button onClick={() => setShowAddForm(true)} className="btn-primary">
          <Plus className="h-4 w-4" />
          Add Property
        </button>
      </div>

      {/* Search & Filter */}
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
        <select className="select">
          <option>All Cities</option>
          <option>Bengaluru</option>
          <option>Mumbai</option>
          <option>Delhi</option>
          <option>Jaipur</option>
          <option>Goa</option>
        </select>
        <select className="select">
          <option>All Status</option>
          <option>Active</option>
          <option>Inactive</option>
        </select>
      </div>

      {/* Empty State */}
      <div className="card py-20 text-center animate-scale-in">
        <div className="mx-auto w-20 h-20 rounded-2xl bg-gray-100 flex items-center justify-center mb-5">
          <Building2 className="h-10 w-10 text-gray-300" />
        </div>
        <h3 className="text-lg font-semibold text-gray-900">No properties yet</h3>
        <p className="mt-2 text-sm text-gray-500 max-w-sm mx-auto leading-relaxed">
          Add your first hotel property to start receiving demand forecasts and
          surge alerts tailored to your location.
        </p>

        {/* Feature highlights */}
        <div className="mt-8 grid grid-cols-1 sm:grid-cols-3 gap-4 max-w-xl mx-auto text-left">
          {[
            { icon: MapPin,     color: "text-brand-500 bg-brand-50",   title: "Location-aware",   desc: "Signals filtered by your city" },
            { icon: BedDouble,  color: "text-green-500 bg-green-50",   title: "Room-level data",  desc: "Forecasts per room type" },
            { icon: DollarSign, color: "text-pulse-500 bg-pulse-50",   title: "Revenue optimised",desc: "Smart pricing recommendations" },
          ].map(({ icon: Icon, color, title, desc }) => (
            <div key={title} className="flex items-start gap-3 rounded-xl border border-gray-100 p-4">
              <div className={`rounded-lg p-2 ${color} flex-shrink-0`}>
                <Icon className="h-4 w-4" />
              </div>
              <div>
                <p className="text-xs font-semibold text-gray-800">{title}</p>
                <p className="text-[11px] text-gray-400 mt-0.5">{desc}</p>
              </div>
            </div>
          ))}
        </div>

        <button
          onClick={() => setShowAddForm(true)}
          className="mt-8 btn-primary mx-auto"
        >
          <Plus className="h-4 w-4" />
          Add Your First Property
        </button>
      </div>

      {/* Add Property Modal */}
      {showAddForm && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-sm animate-fade-in">
          <div className="w-full max-w-lg rounded-2xl bg-white shadow-card-lg animate-scale-in mx-4">
            {/* Modal header */}
            <div className="flex items-center justify-between px-6 py-5 border-b border-gray-100">
              <div className="flex items-center gap-3">
                <div className="rounded-xl bg-brand-50 p-2">
                  <Building2 className="h-5 w-5 text-brand-600" />
                </div>
                <div>
                  <h3 className="text-base font-semibold text-gray-900">Add Property</h3>
                  <p className="text-xs text-gray-400">Register a new hotel property</p>
                </div>
              </div>
              <button
                onClick={() => setShowAddForm(false)}
                className="rounded-lg p-2 text-gray-400 hover:bg-gray-100 hover:text-gray-600 transition-colors"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            {/* Modal body */}
            <form className="px-6 py-5 space-y-4">
              <div>
                <label className="block text-xs font-semibold text-gray-700 mb-1.5">Property Name</label>
                <input type="text" placeholder="e.g., The Grand Palace Hotel" className="input" />
              </div>

              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-semibold text-gray-700 mb-1.5">City</label>
                  <input type="text" placeholder="e.g., Jaipur" className="input" />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-gray-700 mb-1.5">State</label>
                  <input type="text" placeholder="e.g., Rajasthan" className="input" />
                </div>
              </div>

              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-semibold text-gray-700 mb-1.5">Total Rooms</label>
                  <input type="number" placeholder="e.g., 150" className="input" />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-gray-700 mb-1.5">Star Rating</label>
                  <select className="input bg-white">
                    <option>3 Star</option>
                    <option>4 Star</option>
                    <option>5 Star</option>
                    <option>Boutique</option>
                  </select>
                </div>
              </div>

              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-semibold text-gray-700 mb-1.5">Avg Room Rate (₹)</label>
                  <input type="number" placeholder="e.g., 5000" className="input" />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-gray-700 mb-1.5">Chain / Group</label>
                  <input type="text" placeholder="e.g., Taj, ITC, Independent" className="input" />
                </div>
              </div>

              {/* Star rating visual picker */}
              <div>
                <label className="block text-xs font-semibold text-gray-700 mb-2">Property Category</label>
                <div className="flex gap-2">
                  {["Budget", "Mid-scale", "Upscale", "Luxury"].map((cat) => (
                    <button
                      key={cat}
                      type="button"
                      className="flex-1 rounded-lg border border-gray-200 py-2 text-xs font-medium text-gray-600 hover:border-brand-300 hover:bg-brand-50 hover:text-brand-700 transition-all"
                    >
                      {cat}
                    </button>
                  ))}
                </div>
              </div>

              <div className="flex justify-end gap-3 pt-2 border-t border-gray-100">
                <button type="button" onClick={() => setShowAddForm(false)} className="btn-secondary">
                  Cancel
                </button>
                <button type="submit" className="btn-primary">
                  <Building2 className="h-4 w-4" />
                  Add Property
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
